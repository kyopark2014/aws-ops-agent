#!/usr/bin/env python3
"""
AWS Ops Agent Installer using boto3.

Creates an AWS Ops Agent (formerly AWS DevOps Agent; the API is still `devops-agent`)
that monitors this whole account (the agentic-work app is the example the skill describes).
The Agent Space lives in us-east-1 (required by the FinOps specialist); the monitored app is
looked up in app_region (us-west-2). Steps:

    1. IAM role for the Agent Space      (trust: aidevops.amazonaws.com)
    2. IAM role for the operator web app (trust: aidevops.amazonaws.com)
    3. Agent Space ("my-ops-space", change with --space-name)
    4. Association of this AWS account   (accountType "monitor") + validation
    5. Operator web app (IAM auth flow)
    6. A "skill" asset that tells the agent which agentic-work resources exist
       (ECS service, log groups, AgentCore runtime, Lambda), discovered at install time
    7. (opt-in) a daily scheduled check with a custom agent   -> --daily-check

The FinOps specialist is NOT created here: no API/CLI for it exists yet, so add it in the
console (Agent Space > Capabilities > Specialists). See README.md.
Style follows agentic-work/installer.py. Remove everything with uninstaller.py.

COST / SCOPE NOTES
  * The agent is billed per agent-second while it works (investigations, chat, custom
    agents); idle time is free. Steps 1-6 create nothing that runs on its own. The
    daily check (step 7) does run on its own and therefore costs money; it is off by default.
  * AIDevOpsAgentAccessPolicy is an AWS managed, read-oriented policy for the whole
    account (including logs:GetLogEvents and logs:StartQuery). It cannot be narrowed to
    one application through this script; monitoring is account-wide. The skill only guides
    the agent's attention.
  * Log groups may contain user conversation text. Review them before connecting.
"""

import argparse
import json
import logging
import os
import sys
import time
from typing import Any, Dict, List, Optional

import boto3
from botocore.exceptions import ClientError

# Configuration
project_name = "agentic-work"      # application the skill describes
space_name = "my-ops-space"        # Agent Space / IAM role name suffix
region = "us-east-1"        # Agent Space region (FinOps specialist requires us-east-1)
app_region = "us-west-2"    # where the monitored application runs
AGENT_ACCESS_POLICY = "arn:aws:iam::aws:policy/AIDevOpsAgentAccessPolicy"
OPERATOR_ACCESS_POLICY = "arn:aws:iam::aws:policy/AIDevOpsOperatorAppAccessPolicy"
SKILL_NAME = "agentic-work-operations"
CUSTOM_AGENT_NAME = "agentic-work-daily-check"
STATE_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "config.json")


def setup_logging(log_level=logging.INFO):
    """Setup logging configuration."""
    logging.basicConfig(
        level=log_level,
        format="%(asctime)s - %(levelname)s - %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
        handlers=[logging.StreamHandler()],
    )
    return logging.getLogger(__name__)


logger = setup_logging()


class Names:
    """Resource names. Must stay in sync with uninstaller.Names."""

    def __init__(self, app: str, account_id: str, space: str = space_name):
        self.app = app
        self.account_id = account_id
        self.agent_space = space
        self.space_role = f"DevOpsAgentRole-AgentSpace-{space}"
        self.operator_role = f"DevOpsAgentRole-WebappAdmin-{space}"
        self.actions_role = f"DevOpsAgentRole-Actions-{space}"

    def arn(self, role: str) -> str:
        return f"arn:aws:iam::{self.account_id}:role/{role}"


# --------------------------------------------------------------- state file
def load_state() -> Dict[str, Any]:
    try:
        with open(STATE_FILE, encoding="utf-8") as f:
            return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        return {}


def save_state(update: Dict[str, Any]) -> None:
    state = load_state()
    state.update(update)
    with open(STATE_FILE, "w", encoding="utf-8") as f:
        json.dump(state, f, indent=2)
    logger.info(f"✓ Saved state to {STATE_FILE}")


def confirm(message: str, assume_yes: bool) -> bool:
    return True if assume_yes else input(f"{message} (yes/no): ").strip().lower() == "yes"


# ---------------------------------------------------------------------- IAM
def trust_policy(account_id: str, extra_actions: Optional[List[str]] = None) -> Dict[str, Any]:
    return {
        "Version": "2012-10-17",
        "Statement": [
            {
                "Effect": "Allow",
                "Principal": {"Service": "aidevops.amazonaws.com"},
                "Action": ["sts:AssumeRole"] + (extra_actions or []),
                "Condition": {
                    "StringEquals": {"aws:SourceAccount": account_id},
                    "ArnLike": {"aws:SourceArn": f"arn:aws:aidevops:{region}:{account_id}:agentspace/*"},
                },
            }
        ],
    }


def ensure_role(iam, role_name: str, trust: Dict[str, Any], managed_policy: str,
                inline: Optional[Dict[str, Any]] = None, description: str = "",
                extra_inline: Optional[Dict[str, Dict[str, Any]]] = None) -> bool:
    """Create or refresh a role. Returns True when it was newly created."""
    created = False
    try:
        iam.create_role(
            RoleName=role_name,
            AssumeRolePolicyDocument=json.dumps(trust),
            Description=description,
        )
        created = True
        logger.info(f"✓ Created role: {role_name}")
    except ClientError as e:
        if e.response["Error"]["Code"] != "EntityAlreadyExists":
            raise
        iam.update_assume_role_policy(RoleName=role_name, PolicyDocument=json.dumps(trust))
        logger.info(f"  Role exists, trust policy refreshed: {role_name}")
    if managed_policy:
        iam.attach_role_policy(RoleName=role_name, PolicyArn=managed_policy)
    if inline:
        iam.put_role_policy(
            RoleName=role_name,
            PolicyName="AllowCreateServiceLinkedRoles",
            PolicyDocument=json.dumps(inline),
        )
    for policy_name, document in (extra_inline or {}).items():
        iam.put_role_policy(RoleName=role_name, PolicyName=policy_name, PolicyDocument=json.dumps(document))
    return created


def service_linked_role_policy(account_id: str) -> Dict[str, Any]:
    return {
        "Version": "2012-10-17",
        "Statement": [
            {
                "Sid": "AllowCreateServiceLinkedRoles",
                "Effect": "Allow",
                "Action": ["iam:CreateServiceLinkedRole"],
                "Resource": [
                    f"arn:aws:iam::{account_id}:role/aws-service-role/"
                    "resource-explorer-2.amazonaws.com/AWSServiceRoleForResourceExplorer"
                ],
            }
        ],
    }


AGENTCORE_READ_ACTIONS = [
    # Runtime
    "bedrock-agentcore:ListAgentRuntimes",
    "bedrock-agentcore:GetAgentRuntime",
    "bedrock-agentcore:ListAgentRuntimeVersions",
    "bedrock-agentcore:ListAgentRuntimeEndpoints",
    "bedrock-agentcore:GetAgentRuntimeEndpoint",
    # Gateway
    "bedrock-agentcore:ListGateways",
    "bedrock-agentcore:GetGateway",
    "bedrock-agentcore:ListGatewayTargets",
    "bedrock-agentcore:GetGatewayTarget",
    # Memory, Code Interpreter, Browser
    "bedrock-agentcore:ListMemories",
    "bedrock-agentcore:GetMemory",
    "bedrock-agentcore:ListCodeInterpreters",
    "bedrock-agentcore:GetCodeInterpreter",
    "bedrock-agentcore:ListBrowsers",
    "bedrock-agentcore:GetBrowser",
]


def actions_trust_policy(account_id: str, space_id: str) -> Dict[str, Any]:
    """Elevated (directed actions) role: needs SetSourceIdentity + TagSession, scoped to one Agent Space."""
    return {
        "Version": "2012-10-17",
        "Statement": [
            {
                "Effect": "Allow",
                "Principal": {"Service": "aidevops.amazonaws.com"},
                "Action": ["sts:AssumeRole", "sts:SetSourceIdentity", "sts:TagSession"],
                "Condition": {
                    "StringEquals": {"aws:SourceAccount": account_id},
                    "ArnLike": {"aws:SourceArn": f"arn:aws:aidevops:{region}:{account_id}:agentspace/{space_id}"},
                },
            }
        ],
    }


def actions_permission_policy(account_id: str, names: "Names") -> Dict[str, Any]:
    """The ceiling of what the agent can ever change. Deliberately tiny: update one ECS service."""
    return {
        "Version": "2012-10-17",
        "Statement": [
            {
                "Sid": "EcsUpdateAppService",
                "Effect": "Allow",
                "Action": ["ecs:UpdateService"],
                "Resource": f"arn:aws:ecs:{app_region}:{account_id}:service/cluster-for-{names.app}/service-for-{names.app}",
            },
            {"Sid": "EcsRead", "Effect": "Allow",
             "Action": ["ecs:DescribeServices", "ecs:DescribeTasks", "ecs:ListTasks"], "Resource": "*"},
        ],
    }


def agentcore_read_policy() -> Dict[str, Any]:
    """AIDevOpsAgentAccessPolicy cannot list/describe AgentCore resources; add read-only access.

    Deliberately excluded: credential providers, token vault, resource policies, and every
    Create/Update/Delete/Invoke action.
    """
    return {
        "Version": "2012-10-17",
        "Statement": [
            {"Sid": "AgentCoreReadOnly", "Effect": "Allow", "Action": AGENTCORE_READ_ACTIONS, "Resource": "*"}
        ],
    }


# ------------------------------------------------------------ Ops Agent API
def list_all(fn, key: str, **kwargs) -> List[Dict[str, Any]]:
    items, token = [], None
    while True:
        resp = fn(**kwargs, **({"nextToken": token} if token else {}))
        items += resp.get(key, [])
        token = resp.get("nextToken")
        if not token:
            return items


def ensure_agent_space(ops, names: Names) -> str:
    for s in list_all(ops.list_agent_spaces, "agentSpaces"):
        if s.get("name") == names.agent_space:
            logger.info(f"  Agent Space exists: {s['agentSpaceId']}")
            return s["agentSpaceId"]
    resp = ops.create_agent_space(
        name=names.agent_space,
        description=f"Account-wide operations monitoring (skill: {names.app})",
        awsSourceMode="standalone",
    )
    space_id = resp["agentSpace"]["agentSpaceId"]
    logger.info(f"✓ Created Agent Space: {space_id}")
    return space_id


def ensure_aws_association(ops, names: Names, space_id: str) -> None:
    existing = list_all(ops.list_associations, "associations", agentSpaceId=space_id)
    if any("aws" in json.dumps(a.get("configuration", {})) and
           names.account_id in json.dumps(a.get("configuration", {})) for a in existing):
        logger.info("  AWS account already associated")
        return
    config = {
        "aws": {
            "assumableRoleArn": names.arn(names.space_role),
            "accountId": names.account_id,
            "accountType": "monitor",
        }
    }
    # A freshly created role is not always assumable right away.
    for attempt in range(1, 7):
        try:
            ops.associate_service(agentSpaceId=space_id, serviceId="aws", configuration=config)
            logger.info("✓ Associated this AWS account (monitor)")
            return
        except ClientError as e:
            code = e.response["Error"]["Code"]
            if attempt == 6 or code not in ("ValidationException", "AccessDeniedException", "InvalidParameterException"):
                raise
            logger.info(f"  Association not ready ({code}); retrying in 15s ({attempt}/6)")
            time.sleep(15)


def ensure_actions_role(iam, ops, names: Names, space_id: str) -> None:
    """Opt-in: create the elevated role and register it as agentElevatedRoleArn on the association.

    The role alone changes nothing. Directed actions must also be enabled for the Agent Space in
    the console (Configuration tab), and every change still needs per-action operator approval.
    """
    ensure_role(
        iam, names.actions_role, actions_trust_policy(names.account_id, space_id), "",
        extra_inline={"AllowAppEcsActions": actions_permission_policy(names.account_id, names)},
        description=f"AWS Ops Agent actions role (directed actions ceiling) for {names.agent_space}",
    )
    for a in list_all(ops.list_associations, "associations", agentSpaceId=space_id):
        aws_cfg = (a.get("configuration") or {}).get("aws")
        if not aws_cfg or aws_cfg.get("accountId") != names.account_id:
            continue
        role_arn = names.arn(names.actions_role)
        if aws_cfg.get("agentElevatedRoleArn") == role_arn:
            logger.info("  Actions role already registered")
            return
        ops.update_association(
            agentSpaceId=space_id, associationId=a["associationId"],
            configuration={"aws": {"assumableRoleArn": aws_cfg["assumableRoleArn"], "accountId": aws_cfg["accountId"],
                                   "accountType": aws_cfg["accountType"], "agentElevatedRoleArn": role_arn}},
        )
        logger.info(f"✓ Registered actions role: {role_arn} (still disabled until you enable directed actions)")
        return


def ensure_operator_app(ops, names: Names, space_id: str) -> Optional[str]:
    try:
        url = ops.get_operator_app(agentSpaceId=space_id).get("operatorAppUrl")
        if url:
            logger.info(f"  Operator app already enabled: {url}")
            return url
    except ClientError as e:
        if e.response["Error"]["Code"] not in ("ResourceNotFoundException", "ValidationException"):
            raise
    resp = ops.enable_operator_app(
        agentSpaceId=space_id,
        authFlow="iam",
        operatorAppRoleArn=names.arn(names.operator_role),
    )
    logger.info(f"✓ Enabled operator app: {resp.get('operatorAppUrl')}")
    return resp.get("operatorAppUrl")


# -------------------------------------------------- agentic-work discovery
def discover_resources(names: Names) -> Dict[str, List[str]]:
    """Read-only lookup of what belongs to the project, so the skill is accurate."""
    app, app_us = names.app, names.app.replace("-", "_")
    found: Dict[str, List[str]] = {"ecs": [], "agentcore": [], "lambda": [], "logs": []}

    ecs = boto3.client("ecs", region_name=app_region)
    for cluster in ecs.list_clusters().get("clusterArns", []):
        for svc in ecs.list_services(cluster=cluster).get("serviceArns", []):
            if svc.rsplit("/", 1)[-1] == f"service-for-{app}":
                found["ecs"].append(f"cluster {cluster.rsplit('/', 1)[-1]}, service {svc.rsplit('/', 1)[-1]}")

    try:
        ac = boto3.client("bedrock-agentcore-control", region_name=app_region)
        # list_agent_runtimes returns 10 per page, so follow nextToken.
        for rt in list_all(ac.list_agent_runtimes, "agentRuntimes"):
            if rt.get("agentRuntimeName") == app_us:
                found["agentcore"].append(f"{rt['agentRuntimeName']} (id {rt['agentRuntimeId']}, status {rt.get('status')})")
    except ClientError as e:
        logger.warning(f"  AgentCore lookup skipped: {e.response['Error']['Code']}")

    lam = boto3.client("lambda", region_name=app_region)
    for page in lam.get_paginator("list_functions").paginate():
        found["lambda"] += [f["FunctionName"] for f in page["Functions"] if app in f["FunctionName"]]

    logs = boto3.client("logs", region_name=app_region)
    for page in logs.get_paginator("describe_log_groups").paginate():
        for g in page["logGroups"]:
            n = g["logGroupName"]
            if app in n or app_us in n:
                found["logs"].append(n)
    return found


def build_skill_text(names: Names, found: Dict[str, List[str]]) -> str:
    def block(title: str, items: List[str]) -> str:
        return f"## {title}\n" + ("\n".join(f"- {i}" for i in items) if items else "- (none found at install time)") + "\n"

    return (
        f"# {names.app} operations\n\n"
        f"Use this skill when asked about the health, errors, latency or behavior of the "
        f"{names.app} application in AWS account {names.account_id}, region {app_region}.\n\n"
        + block("ECS (Web UI / API server)", found["ecs"])
        + "\n" + block("AgentCore Runtime (agent)", found["agentcore"])
        + "\n" + block("Lambda (schedule)", found["lambda"])
        + "\n" + block("CloudWatch log groups", found["logs"])
        + "\n## Guidance\n"
        "- Check ECS running vs desired count and recent deployment events first.\n"
        "- Then look at ERROR / Exception lines in the ECS and AgentCore runtime log groups for the time window asked.\n"
        "- Other services share this account (ob-note, ai-portal, litellm, ...). Do not report on them unless asked.\n"
        "- Log lines may contain user message text. Summarize; do not quote user content or tokens verbatim.\n"
    )


def ensure_skill(ops, space_id: str, text: str) -> Optional[str]:
    for a in list_all(ops.list_assets, "items", agentSpaceId=space_id, assetType="skill"):
        if (a.get("metadata") or {}).get("name") == SKILL_NAME:
            logger.info(f"  Skill exists: {a['assetId']} (not updated; delete it to refresh)")
            return a["assetId"]
    resp = ops.create_asset(
        agentSpaceId=space_id,
        assetType="skill",
        metadata={
            "name": SKILL_NAME,
            "description": f"Where {project_name} runs and how to check its health.",
            "agent_types": ["GENERIC"],
        },
        content={"file": {"path": "SKILL.md", "body": {"text": text}}},
    )
    asset_id = resp["asset"]["assetId"]
    logger.info(f"✓ Created skill: {asset_id}")
    return asset_id


def ensure_daily_check(ops, space_id: str, skill_id: str) -> Optional[str]:
    """Opt-in: a custom agent run once a day by a time-based trigger (costs money)."""
    agent_id = None
    for a in list_all(ops.list_assets, "items", agentSpaceId=space_id, assetType="custom_agent"):
        if (a.get("metadata") or {}).get("name") == CUSTOM_AGENT_NAME:
            agent_id = a["assetId"]
    if not agent_id:
        resp = ops.create_asset(
            agentSpaceId=space_id,
            assetType="custom_agent",
            metadata={"name": CUSTOM_AGENT_NAME, "skills": [skill_id]},
            content={"file": {"path": "AGENT.md", "body": {"text": (
                f"# {project_name} daily check\n"
                f"Using the {SKILL_NAME} skill, report: ECS running vs desired count, errors in the "
                "last 24 hours (grouped by message), and anything that looks degraded. Keep it short.\n")}}},
        )
        agent_id = resp["asset"]["assetId"]
        logger.info(f"✓ Created custom agent: {agent_id}")
    for t in list_all(ops.list_triggers, "items", agentSpaceId=space_id):
        if f"custom:{agent_id}" in json.dumps(t.get("action", {})):
            logger.info(f"  Daily trigger exists: {t['triggerId']}")
            return t["triggerId"]
    resp = ops.create_trigger(
        agentSpaceId=space_id,
        type="TIME_BASED",
        condition={"schedule": {"expression": "rate(1 day)"}},
        action={"actionType": "create:task", "task": {"agent": f"custom:{agent_id}"}},
        status="Active",
    )
    trigger_id = resp["trigger"]["triggerId"]
    logger.info(f"✓ Created daily trigger: {trigger_id}")
    return trigger_id


# --------------------------------------------------------------------- main
def main():
    parser = argparse.ArgumentParser(description="AWS Ops Agent Installer (account-wide monitoring)")
    parser.add_argument("--app-name", default=project_name, help=f"Application the skill describes (default: {project_name})")
    parser.add_argument("--space-name", default=space_name, help=f"Agent Space name (default: {space_name})")
    parser.add_argument("--dry-run", action="store_true",
                        help="Discover agentic-work resources and print the plan; creates nothing")
    parser.add_argument("--daily-check", action="store_true",
                        help="Also create a custom agent + daily trigger (the agent then runs by itself and is billed)")
    parser.add_argument("--actions-role", action="store_true",
                        help="Also create the Actions (elevated) role and register it; agent changes stay off until enabled in the console")
    parser.add_argument("--no-operator-app", action="store_true", help="Skip enabling the operator web app")
    parser.add_argument("--yes", action="store_true", help="Skip confirmation prompt")
    args = parser.parse_args()

    account_id = boto3.client("sts", region_name=region).get_caller_identity()["Account"]
    names = Names(args.app_name, account_id, args.space_name)
    logger.info(f"Account {account_id}, Agent Space region {region}, app region {app_region}, app '{names.app}'")

    found = discover_resources(names)
    for k, v in found.items():
        logger.info(f"  discovered {k}: {len(v)}")
    if not any(found.values()):
        sys.exit(f"Nothing named '{names.app}' found in {app_region}; check --app-name.")

    logger.info("Plan:")
    logger.info(f"  IAM roles   : {names.space_role}, {'' if args.no_operator_app else names.operator_role}")
    logger.info(f"  Agent Space : {names.agent_space} (standalone)")
    logger.info("  Association : this account as 'monitor', then validate")
    logger.info(f"  Operator app: {'skipped' if args.no_operator_app else 'enabled (IAM auth)'}")
    logger.info(f"  Skill       : {SKILL_NAME}")
    logger.info(f"  Daily check : {'YES (billed per agent-second)' if args.daily_check else 'no'}")
    if args.dry_run:
        print("\n--- skill text ---\n" + build_skill_text(names, found))
        return

    if not confirm("Create these resources? The agent reads logs and resources account-wide "
                   "through the AWS managed AIDevOpsAgentAccessPolicy.", args.yes):
        logger.info("Cancelled.")
        return

    iam = boto3.client("iam", region_name=region)
    ops = boto3.client("devops-agent", region_name=region)

    created = ensure_role(
        iam, names.space_role, trust_policy(account_id), AGENT_ACCESS_POLICY,
        inline=service_linked_role_policy(account_id),
        extra_inline={"AllowAgentCoreRuntimeRead": agentcore_read_policy()},
        description=f"AWS Ops Agent space role for {names.app}",
    )
    if not args.no_operator_app:
        created |= ensure_role(
            iam, names.operator_role, trust_policy(account_id, ["sts:TagSession"]), OPERATOR_ACCESS_POLICY,
            description=f"AWS Ops Agent operator app role for {names.app}",
        )
    if created:
        logger.info("  Waiting 15s for IAM propagation...")
        time.sleep(15)

    space_id = ensure_agent_space(ops, names)
    save_state({"projectName": names.app, "space_name": names.agent_space, "region": region, "appRegion": app_region, "accountId": account_id,
                "agent_space_id": space_id, "space_role": names.space_role,
                "operator_role": None if args.no_operator_app else names.operator_role})

    ensure_aws_association(ops, names, space_id)
    if args.actions_role:
        ensure_actions_role(iam, ops, names, space_id)
    try:
        ops.validate_aws_associations(agentSpaceId=space_id)
        logger.info("✓ Validated AWS associations")
    except ClientError as e:
        logger.warning(f"  validate_aws_associations: {e.response['Error']['Code']}: {e.response['Error'].get('Message', '')}")

    url = None if args.no_operator_app else ensure_operator_app(ops, names, space_id)
    skill_id = ensure_skill(ops, space_id, build_skill_text(names, found))
    trigger_id = ensure_daily_check(ops, space_id, skill_id) if args.daily_check and skill_id else None

    save_state({"operator_app_url": url, "skill_asset_id": skill_id, "daily_trigger_id": trigger_id})
    logger.info("Done.")
    if url:
        logger.info(f"Open the operator web app: {url}")
    logger.info("Ask it e.g.: 'Is service-for-agentic-work healthy? Summarize errors in the last hour.'")


if __name__ == "__main__":
    main()
