#!/usr/bin/env python3
"""
AWS Ops Agent Uninstaller.

Deletes what installer.py created in us-east-1 (Agent Space "my-ops-space"), in this order:

    1. Daily trigger and custom agent / skill assets (if any)
    2. Operator web app (disabled)
    3. Agent Space (this also removes its associations and investigation data)
    4. IAM roles (managed policy detached, inline policy removed)

Deletion is irreversible: investigation history of the Agent Space is lost.
Without --yes the script lists what it found and asks for confirmation.
Use --dry-run to only list. The FinOps specialist link goes away with the Agent Space; the
FinOps agent space itself is not touched.
"""

import argparse
import json
import logging
import os
import sys
from typing import Any, Dict, List, Optional

import boto3
from botocore.exceptions import ClientError

region = "us-east-1"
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


def load_state() -> Dict[str, Any]:
    try:
        with open(STATE_FILE, encoding="utf-8") as f:
            return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        return {}


def list_all(fn, key: str, **kwargs) -> List[Dict[str, Any]]:
    items, token = [], None
    while True:
        resp = fn(**kwargs, **({"nextToken": token} if token else {}))
        items += resp.get(key, [])
        token = resp.get("nextToken")
        if not token:
            return items


def _is_missing(e: ClientError) -> bool:
    return e.response["Error"]["Code"] in ("ResourceNotFoundException", "NoSuchEntity", "NotFound")


class Names:
    """Must stay in sync with installer.Names."""

    def __init__(self, app: str, space: str):
        self.app = app
        self.agent_space = space
        self.space_role = f"DevOpsAgentRole-AgentSpace-{space}"
        self.operator_role = f"DevOpsAgentRole-WebappAdmin-{space}"
        self.actions_role = f"DevOpsAgentRole-Actions-{space}"


def find_space_id(ops, names: Names, state: Dict[str, Any]) -> Optional[str]:
    spaces = list_all(ops.list_agent_spaces, "agentSpaces")
    saved = state.get("agent_space_id")
    for s in spaces:
        if s["agentSpaceId"] == saved:
            return saved
    return next((s["agentSpaceId"] for s in spaces if s.get("name") == names.agent_space), None)


def role_exists(iam, name: str) -> bool:
    try:
        iam.get_role(RoleName=name)
        return True
    except ClientError as e:
        if _is_missing(e):
            return False
        raise


def delete_role(iam, role_name: str) -> None:
    try:
        for p in iam.list_attached_role_policies(RoleName=role_name)["AttachedPolicies"]:
            iam.detach_role_policy(RoleName=role_name, PolicyArn=p["PolicyArn"])
        for n in iam.list_role_policies(RoleName=role_name)["PolicyNames"]:
            iam.delete_role_policy(RoleName=role_name, PolicyName=n)
        iam.delete_role(RoleName=role_name)
        logger.info(f"✓ Deleted role {role_name}")
    except ClientError as e:
        if not _is_missing(e):
            logger.error(f"✗ Could not delete role {role_name}: {e}")


def main():
    parser = argparse.ArgumentParser(description="AWS Ops Agent Uninstaller")
    parser.add_argument("--app-name", help="Name used by installer.py (default: from config.json, else 'agentic-work')")
    parser.add_argument("--space-name", help="Agent Space name (default: from config.json, else 'my-ops-space')")
    parser.add_argument("--dry-run", action="store_true", help="List what would be deleted, then stop")
    parser.add_argument("--keep-roles", action="store_true", help="Delete the Agent Space but keep the IAM roles")
    parser.add_argument("--yes", action="store_true", help="Skip confirmation prompt and proceed with deletion")
    args = parser.parse_args()

    state = load_state()
    app = args.app_name or state.get("projectName") or "agentic-work"
    names = Names(app, args.space_name or state.get("space_name") or "my-ops-space")
    ops = boto3.client("devops-agent", region_name=region)
    iam = boto3.client("iam", region_name=region)

    space_id = find_space_id(ops, names, state)
    roles = [r for r in (names.space_role, names.operator_role, names.actions_role) if role_exists(iam, r)]

    logger.info(f"Region {region}, app '{app}'. Resources found:")
    triggers: List[Dict[str, Any]] = []
    assets: List[Dict[str, Any]] = []
    if space_id:
        logger.info(f"  Agent Space : {names.agent_space} ({space_id})")
        triggers = list_all(ops.list_triggers, "items", agentSpaceId=space_id)
        assets = list_all(ops.list_assets, "items", agentSpaceId=space_id)
        logger.info(f"  Triggers    : {len(triggers)}   Assets: {len(assets)}")
    for r in roles:
        logger.info(f"  IAM role    : {r}{'  (kept: --keep-roles)' if args.keep_roles else ''}")
    if not space_id and not roles:
        logger.info("  (nothing)")
        return
    if args.dry_run:
        return

    if not args.yes:
        if input("\nThis cannot be undone; the Agent Space's investigation history is lost. "
                 "Are you sure you want to continue? (yes/no): ").strip().lower() != "yes":
            logger.info("Cancelled.")
            return

    if space_id:
        for t in triggers:
            try:
                ops.delete_trigger(agentSpaceId=space_id, triggerId=t["triggerId"])
                logger.info(f"✓ Deleted trigger {t['triggerId']}")
            except ClientError as e:
                if not _is_missing(e):
                    logger.warning(f"  trigger {t['triggerId']}: {e.response['Error']['Code']}")
        for a in assets:
            try:
                ops.delete_asset(agentSpaceId=space_id, assetId=a["assetId"])
                logger.info(f"✓ Deleted asset {a['assetId']}")
            except ClientError as e:
                if not _is_missing(e):
                    logger.warning(f"  asset {a['assetId']}: {e.response['Error']['Code']}")
        # DisableOperatorApp needs the auth flow; iam and idp can be enabled at the same time.
        for flow in ("iam", "idc", "idp"):
            try:
                ops.disable_operator_app(agentSpaceId=space_id, authFlow=flow)
                logger.info(f"✓ Disabled operator app ({flow})")
            except ClientError as e:
                logger.info(f"  operator app ({flow}): {e.response['Error']['Code']} (continuing)")
        try:
            ops.delete_agent_space(agentSpaceId=space_id)
            logger.info(f"✓ Deleted Agent Space {space_id}")
        except ClientError as e:
            if not _is_missing(e):
                logger.error(f"✗ delete_agent_space failed: {e.response['Error']['Code']}: "
                             f"{e.response['Error'].get('Message', '')}")
                logger.error("IAM roles are kept because the Agent Space still exists.")
                sys.exit(1)

    if not args.keep_roles:
        for r in roles:
            delete_role(iam, r)

    if os.path.exists(STATE_FILE) and not args.keep_roles:
        os.remove(STATE_FILE)
        logger.info("✓ Removed local config.json")
    logger.info("Done.")


if __name__ == "__main__":
    main()
