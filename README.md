# AWS Ops Agent

AWS Ops Agent(구 AWS DevOps Agent)로 시스템의 운영 상태를 조사하고, 채팅으로 질의하며, agentic-work 배포에 연결하는 방법을 정리합니다. 계정 전체를 감시하는 Agent Space(`my-ops-space`)를 us-east-1에 만들고, FinOps Specialist를 붙입니다.

참고 노트: [AWS Ops Agent 활용](https://vault.my-agentic-ai.click/s/p_jJ8bYhc1qaqD0OzKy2TCAK)

## 목차

- [AWS Ops Agent란](#aws-ops-agent란)
- [이름과 CLI](#이름과-cli)
- [핵심 기능](#핵심-기능)
- [적용 방법](#적용-방법)
- [생성과 실행 (코드)](#생성과-실행-코드)
- [agentic-work에 적용하기](#agentic-work에-적용하기)
- [운영자 Web App](#운영자-web-app)
- [Entra-ID 인증](#entra-id-인증)
- [접근 제한](#접근-제한)
- [Actions role (Directed actions)](#actions-role-directed-actions)
- [AWS Ops Agent for FinOps](#aws-ops-agent-for-finops)
  - [AWS Ops Agent for FinOps란?](#aws-ops-agent-for-finops란)
  - [FinOps Specialist 연결](#finops-specialist-연결)
- [설치·삭제 스크립트](#설치삭제-스크립트)
- [Chat으로 사용하기](#chat으로-사용하기)
- [대화 히스토리 (short-term memory)](#대화-히스토리-short-term-memory)
- [리포트(Artifact)와 Skills](#리포트artifact와-skills)
- [비용](#비용)
- [보안 주의사항](#보안-주의사항)
- [참고](#참고)

---

## AWS Ops Agent란

AWS Ops Agent는 **항상 대기하는 AI 운영 팀원**입니다. 인시던트를 조사·해결하고 재발을 예방하며, 애플리케이션의 신뢰성과 성능을 개선하고, SRE 작업을 요청받는 즉시 처리합니다.

- AWS는 이 서비스를 **Frontier Agent**로 분류합니다. 장시간 자율적으로 작업하고 대규모 환경을 다룰 수 있는 에이전트라는 뜻입니다.
- AWS뿐 아니라 멀티클라우드·온프레미스도 지원합니다.
- re:Invent 2025에서 프리뷰로 공개된 뒤 GA되면서 명칭이 **AWS Ops Agent**로 바뀌었습니다.
- 서비스 principal은 `aidevops.amazonaws.com`, CLI/API는 아직 `aws devops-agent`입니다.

운영은 두 콘솔로 나뉩니다.

| 콘솔 | 용도 |
|---|---|
| AWS Management Console (관리자) | Agent Space 생성, 외부 도구 연동, 접근 제어 |
| Ops Agent Web App (운영자) | 인시던트 조사, Chat, 토폴로지, 개선 권장 사항 검토 |

**Agent Space**는 에이전트가 접근·조사할 수 있는 범위를 정하는 논리적 컨테이너입니다. 연결된 AWS 계정, 외부 도구 연동, 권한이 여기에 담깁니다. 데이터(조사 결과, 토폴로지, 권장 사항)는 Agent Space를 만든 리전에 저장됩니다.

---

## 이름과 CLI

| | 이름 |
|---|---|
| 제품명 | **AWS Ops Agent** |
| 이전 이름 | AWS DevOps Agent |
| CLI / API | `aws devops-agent` (`aws ops-agent` 없음) |
| 문서 URL | `docs.aws.amazon.com/devopsagent/...` |

```bash
aws devops-agent help
```

- AWS CLI가 오래되면 명령이 보이지 않을 수 있습니다. `devops-agent`가 없으면 CLI를 업그레이드하세요.
- 같은 CLI의 `devops-guru`(Amazon DevOps Guru)는 **별개 서비스**입니다.

---

## 핵심 기능

### 프로덕션 운영

| 기능 | 내용 |
|---|---|
| 자동 인시던트 조사 | 알림·티켓이 오면 텔레메트리·코드·배포 데이터를 분석해 근본 원인을 찾습니다. |
| 완화 계획 | 조치·검증·롤백을 단계별로 제시하고, 코딩 에이전트가 실행할 수 있는 agent-ready spec을 만듭니다. |
| 선제적 예방 | 과거 인시던트 패턴으로 관찰성·인프라·거버넌스·코드 최적화 개선안을 제시합니다. |
| 인시던트 조율 | Slack, ServiceNow, PagerDuty로 결과와 조치를 전달합니다. |
| 즉시 SRE 작업 | 자연어 Chat으로 리소스 상태, 배포 이력, 인시던트 패턴을 조회합니다. |
| AWS Support 연동 | 조사 내용을 담아 Support 케이스를 만들 수 있습니다. |

### Code Change Risk Analysis (릴리스 관리)

- PR 단계에서 정책 준수, 리포지토리 간 의존성, IAM 권한 확대를 검토합니다.
- 변경이 모니터링·알람·데이터 흐름을 깨뜨리는지 미리 확인합니다.
- 검증 환경에서 빌드·테스트를 실행하고 결과를 PR·IDE·CI/CD로 전달합니다.

### 연동 대상

| 분류 | 도구 |
|---|---|
| CI/CD | GitHub, GitLab |
| 관찰성 | CloudWatch, Datadog, Splunk, New Relic, Dynatrace |
| 티켓·알림 | ServiceNow, PagerDuty, Slack |
| 사내 도구 | BYO MCP (Grafana, Prometheus 등) |

---

## 적용 방법

### 리전

- 서울(`ap-northeast-2`)을 포함해 여러 리전에서 사용할 수 있습니다. 국내 데이터 보관이 필요하면 서울을 선택하세요.
- **한 리전의 Agent Space로 계정의 모든 리전 리소스를 모니터링**할 수 있습니다. 리전마다 Agent Space를 만들 필요는 없습니다.
- Networking specialist(프리뷰)는 서울 미지원, FinOps specialist(프리뷰)는 us-east-1만 지원합니다.
- **Agent Space의 리전은 변경할 수 없습니다.** 다른 리전으로 옮기려면 새 리전에 새로 만들고 기존 Space를 삭제해야 하며, 대화·조사 이력은 옮겨지지 않습니다.
- 이 repo의 installer는 FinOps specialist 요건 때문에 Agent Space를 **us-east-1**에 만듭니다. 모니터링 대상 앱(ECS, AgentCore, Lambda, 로그)은 **us-west-2**에서 찾습니다. 코드에서는 `region`(Space)과 `app_region`(앱)으로 구분합니다([설치·삭제 스크립트](#설치삭제-스크립트)).

### 설정 단계

| 단계 | 작업 | 필수 |
|---|---|---|
| ① | Agent Space 생성 (이름, 응답 언어 Korean 권장) | 필수 |
| ② | monitor 계정용 IAM Role (`AIDevOpsAgentAccessPolicy`) | 필수 |
| ③ | Operator Web App 활성화 | 필수 |
| ④ | 추가 계정(source) 연결 | 선택 |
| ⑤ | GitHub, Slack, ServiceNow, Datadog 등 연동 | 선택 |
| ⑥ | Skill, Custom Agent, Trigger | 선택 |
| ⑦ | IAM Identity Center / 외부 IdP 인증 | 운영 환경 권장 |

### 콘솔로 설정

1. Ops Agent 콘솔에서 **Create Agent Space**를 선택합니다.
2. Name·Description을 넣고 Agent response language를 `Korean (Korea)`로 설정합니다.
3. 리소스 접근 Role을 지정합니다(자동 생성 권장 / 기존 Role / 정책 템플릿).
4. Web App용 Role도 지정합니다.
5. Content safety guardrail·태그·Specialist를 필요 시 설정한 뒤 Create합니다.
6. 상세 화면의 **Operator access**로 Web App에 들어가면 설정이 완료된 것입니다.

### CLI로 설정

정확한 신뢰 정책 JSON은 공식 CLI 온보딩 가이드와 `aws devops-agent <command> help`를 확인하세요. 흐름만 요약합니다.

```bash
REGION=us-east-1   # FinOps specialist를 쓸 계획이면 us-east-1 (아니면 ap-northeast-2 등)
ACCOUNT_ID=<ACCOUNT_ID>

# ① Agent Space Role (trust: aidevops.amazonaws.com + SourceAccount/SourceArn)
aws iam create-role --role-name DevOpsAgentRole-AgentSpace \
  --assume-role-policy-document file://agentspace-trust.json
aws iam attach-role-policy --role-name DevOpsAgentRole-AgentSpace \
  --policy-arn arn:aws:iam::aws:policy/AIDevOpsAgentAccessPolicy
# Resource Explorer 서비스 연결 역할용 iam:CreateServiceLinkedRole 인라인 정책 추가

# ② Operator Role (trust에 sts:TagSession 포함)
aws iam create-role --role-name DevOpsAgentRole-WebappAdmin \
  --assume-role-policy-document file://operator-trust.json
aws iam attach-role-policy --role-name DevOpsAgentRole-WebappAdmin \
  --policy-arn arn:aws:iam::aws:policy/AIDevOpsOperatorAppAccessPolicy

# ③ Agent Space
aws devops-agent create-agent-space --name "my-ops-space" \
  --description "Account-wide operations monitoring" --region $REGION
SPACE_ID=<AGENT_SPACE_ID>

# ④ 계정 연결 (monitor)
aws devops-agent associate-service --agent-space-id $SPACE_ID --service-id aws \
  --configuration "{\"aws\":{\"assumableRoleArn\":\"arn:aws:iam::${ACCOUNT_ID}:role/DevOpsAgentRole-AgentSpace\",\"accountId\":\"${ACCOUNT_ID}\",\"accountType\":\"monitor\"}}" \
  --region $REGION
aws devops-agent validate-aws-associations --agent-space-id $SPACE_ID --region $REGION

# ⑤ Web App (auth-flow: iam | idc | idp)
aws devops-agent enable-operator-app --agent-space-id $SPACE_ID --auth-flow iam \
  --operator-app-role-arn "arn:aws:iam::${ACCOUNT_ID}:role/DevOpsAgentRole-WebappAdmin" \
  --region $REGION
```

Web App URL 형식: `https://<agentSpaceId>.aidevops.global.app.aws`

---

## 생성과 실행 (코드)

아래는 이 repo의 `installer.py` / `application/server.py`와 같은 흐름을 짧게 옮긴 예입니다. IAM Role은 이미 만들어 두었다고 가정합니다.

### 생성: Agent Space → 계정 연결 → Web App → Skill

```python
import boto3

REGION = "us-east-1"  # Agent Space 리전 (모니터링 대상 앱은 다른 리전이어도 됩니다)
ACCOUNT_ID = "123456789012"
SPACE_ROLE = f"arn:aws:iam::{ACCOUNT_ID}:role/DevOpsAgentRole-AgentSpace-my-ops-space"
OP_ROLE = f"arn:aws:iam::{ACCOUNT_ID}:role/DevOpsAgentRole-WebappAdmin-my-ops-space"

ops = boto3.client("devops-agent", region_name=REGION)

# 1) Agent Space 생성 (에이전트의 작업 범위)
space = ops.create_agent_space(
    name="my-ops-space",
    description="Account-wide operations monitoring",
    awsSourceMode="standalone",
)
space_id = space["agentSpace"]["agentSpaceId"]

# 2) 이 계정을 monitor로 연결 (토폴로지·로그 조회 시작)
ops.associate_service(
    agentSpaceId=space_id,
    serviceId="aws",
    configuration={
        "aws": {
            "assumableRoleArn": SPACE_ROLE,
            "accountId": ACCOUNT_ID,
            "accountType": "monitor",
        }
    },
)
ops.validate_aws_associations(agentSpaceId=space_id)

# 3) 운영자 Web App 활성화
app = ops.enable_operator_app(
    agentSpaceId=space_id,
    authFlow="iam",
    operatorAppRoleArn=OP_ROLE,
)
print(app["operatorAppUrl"])  # https://<space_id>.aidevops.global.app.aws

# 4) Skill 등록 (우리 환경 조사 절차)
skill = ops.create_asset(
    agentSpaceId=space_id,
    assetType="skill",
    metadata={
        "name": "agentic-work-operations",
        "description": "Where agentic-work runs and how to check its health.",
        "agent_types": ["GENERIC"],
    },
    content={
        "file": {
            "path": "SKILL.md",
            "body": {
                "text": (
                    "# agentic-work operations\n\n"
                    "## ECS\n- service-for-agentic-work\n\n"
                    "## Guidance\n"
                    "- Check ECS running vs desired count first.\n"
                )
            },
        }
    },
)
print(skill["asset"]["assetId"])
```

한 줄로 설치하려면:

```bash
python3 installer.py --dry-run   # 계획만
python3 installer.py             # 위 단계를 모두 수행
```

### 실행: Chat으로 질문하기

에이전트를 “실행”한다는 것은 보통 **대화를 만들고 메시지를 보내는 것**입니다. 응답은 이벤트 스트림입니다.

```python
import boto3

REGION = "us-east-1"
SPACE_ID = "<AGENT_SPACE_ID>"  # config.json 또는 installer 출력값
USER_ID = "local-user"         # [a-zA-Z0-9_.-]+ 만 허용

ops = boto3.client("devops-agent", region_name=REGION)

# 1) 대화 생성 → executionId
chat = ops.create_chat(
    agentSpaceId=SPACE_ID,
    userId=USER_ID,
    userType="IAM",
)
execution_id = chat["executionId"]

# 2) 질문 전송 → 스트림으로 답변
resp = ops.send_message(
    agentSpaceId=SPACE_ID,
    executionId=execution_id,
    content="service-for-agentic-work ECS가 정상인지 한 문장으로 알려줘",
    userId=USER_ID,
)

for event in resp["events"]:
    for name, payload in event.items():
        if name == "heartbeat":
            continue
        # contentBlockStart / contentBlockDelta / contentBlockStop / responseCompleted …
        print(name, payload)
```

로컬 UI로 같은 흐름을 쓰려면:

```bash
./run_local.sh   # http://localhost:8501/ 에서 채팅
```

UI 서버는 내부에서 `create_chat` → `send_message`를 호출하고, 이벤트를 SSE로 브라우저에 중계합니다 (`application/server.py`).

### (선택) 정기 실행: Custom Agent + Trigger

Chat 없이 스케줄로 돌리려면 커스텀 에이전트와 트리거를 만듭니다. **자동으로 돌며 과금**됩니다.

```python
# Custom Agent
agent = ops.create_asset(
    agentSpaceId=space_id,
    assetType="custom_agent",
    metadata={"name": "agentic-work-daily-check", "skills": [skill_id]},
    content={
        "file": {
            "path": "AGENT.md",
            "body": {
                "text": (
                    "# daily check\n"
                    "ECS running vs desired, last 24h errors. Keep it short.\n"
                )
            },
        }
    },
)
agent_id = agent["asset"]["assetId"]

# 하루 1회 실행 (UTC)
trigger = ops.create_trigger(
    agentSpaceId=space_id,
    type="TIME_BASED",
    condition={"schedule": {"expression": "rate(1 day)"}},
    action={
        "actionType": "create:task",
        "task": {"agent": f"custom:{agent_id}"},
    },
    status="Active",
)
print(trigger["trigger"]["triggerId"])
```

```bash
python3 installer.py --daily-check   # 위 옵션까지 포함
```

---

## agentic-work에 적용하기

운영 상태를 확인할 때 연결할 대상입니다.

| 종류 | 이름 |
|---|---|
| ECS 서비스 | `service-for-agentic-work` |
| AgentCore Runtime | `agentic_work` |
| 로그 | `/ecs/app-for-agentic-work`, AgentCore runtime/eval 로그, Lambda 스케줄 로그 |

같은 계정에 `service-for-ob-note`, `litellm-service`, `service-for-ai-portal` 등도 있습니다. `AIDevOpsAgentAccessPolicy`는 계정 전체 읽기 위주라 agentic-work만으로 좁히기 어렵습니다. skill로 에이전트 주의를 유도합니다.

**현실적인 시작**

- agentic-work 전용 CloudWatch 알람이 없으면 알람 트리거 조사는 당장 쓰기 어렵습니다.
- **Chat으로 직접 질문**하는 방식부터 시작하세요. 예: "service-for-agentic-work의 최근 1시간 오류 로그를 요약해 줘."
- 알람을 만든 뒤 Trigger로 자동 조사를 확장할 수 있습니다.


### AgentCore 조회 권한

`AIDevOpsAgentAccessPolicy`에는 AgentCore 리소스를 조회하는 권한이 없습니다. 에이전트가 조사하면 `bedrock-agentcore:List*`가 `AccessDenied`로 거부되어, Runtime의 컨테이너 이미지·프로토콜(HTTP, MCP)·인증 방식·네트워크 모드·엔드포인트·실행 역할과 Gateway, Memory, Code Interpreter, Browser를 확인하지 못합니다. 에이전트가 거부된 액션을 알려 준 순서대로 추가했습니다(2026-12-16).

`installer.py`는 에이전트 역할 `DevOpsAgentRole-AgentSpace-my-ops-space`에 읽기 전용 인라인 정책 `AllowAgentCoreRuntimeRead`를 붙입니다(`AGENTCORE_READ_ACTIONS`). 기존 역할에는 같은 정책을 직접 반영했습니다. 정책 이름은 처음 Runtime만 열었을 때의 이름을 그대로 쓰며, 내용은 아래 전체입니다.

| 리소스 | 허용 (`bedrock-agentcore:`) |
|---|---|
| Runtime | `ListAgentRuntimes`, `GetAgentRuntime`, `ListAgentRuntimeVersions`, `ListAgentRuntimeEndpoints`, `GetAgentRuntimeEndpoint` |
| Gateway | `ListGateways`, `GetGateway`, `ListGatewayTargets`, `GetGatewayTarget` |
| Memory | `ListMemories`, `GetMemory` |
| Code Interpreter | `ListCodeInterpreters`, `GetCodeInterpreter` |
| Browser | `ListBrowsers`, `GetBrowser` |

- 요청받은 `List*`에 상세 조회 `Get*`를 짝지어 넣었습니다. `List`만으로는 이름과 ID 정도만 나와 구성을 볼 수 없기 때문입니다. Gateway는 연결된 도구 목록을 보려고 `*GatewayTarget`도 넣었습니다.
- **일부러 뺀 것:** `Create*`, `Update*`, `Delete*`, `InvokeAgentRuntime`, 그리고 자격 증명을 다루는 `Get*CredentialProvider`, `GetTokenVault`, `GetResourcePolicy`입니다. 시뮬레이션에서 `DeleteGateway`, `DeleteMemory`, `GetOauth2CredentialProvider`, `InvokeAgentRuntime`이 모두 `implicitDeny`임을 확인했습니다.
- `Resource`는 `*`라서 이 계정의 모든 AgentCore 리소스(agentic-work 외 서비스 포함)의 구성이 보입니다. 이미지 URI, 실행 역할, Gateway 대상 설정 같은 값이 에이전트 답변에 인용될 수 있으니 민감한 값은 환경변수에 넣지 마세요.
- Evaluation, Policy, Registry, Harness 등 다른 AgentCore 리소스는 조사에 필요해 거부되면 같은 방식으로 읽기 권한만 추가하세요.

---

## 운영자 Web App

Agent Space마다 하나씩 생기는 웹 UI입니다. 인시던트 조사, Chat, 토폴로지, 개선 권장 사항, Skill·Memory 같은 Knowledge를 여기서 봅니다. `installer.py`가 `enable-operator-app`으로 켭니다.

### URL 구조

| URL | 의미 |
|---|---|
| `https://<agentSpaceId>.aidevops.global.app.aws` | 그 Agent Space의 Web App 주소. Space마다 다릅니다. |
| `…/chat/<executionId>` | Web App 안의 **대화 하나**. `create_chat`이 돌려주는 `executionId`와 같습니다. |

- 현재 주소: `config.json`의 `operator_app_url` 또는 `aws devops-agent get-operator-app --agent-space-id <ID> --region us-east-1`
- **Agent Space를 삭제하면 Web App URL과 모든 `/chat/…` URL이 함께 사라집니다.** 이전 Space의 URL은 북마크해도 열리지 않으므로, 리전 이전이나 재설치 후에는 새 주소로 바꾸세요.
- 대화 URL은 그 Space의 대화 이력을 가리킬 뿐, 대화 내용을 담고 있지 않습니다.

### 인증

**URL만 알아서는 사용할 수 없습니다.** 다만 로그인 화면 이전의 정적 페이지(HTML 껍데기)는 인증 없이 내려옵니다. 2026-12-15에 `curl`로 확인했을 때 `/`와 임의의 `/chat/<가짜 ID>` 모두 같은 641바이트 HTML(`200`)을 반환했습니다(S3+CloudFront). 대화·조사 데이터를 가져오는 API 호출 쪽 인증은 실제로 시험하지 않았고, 아래는 공식 문서([IAM / IAM Identity Center / IdP](https://docs.aws.amazon.com/devopsagent/latest/userguide/))의 설명입니다.

| `--auth-flow` | 로그인 방식 | 용도 |
|---|---|---|
| `iam` (현재) | AWS 콘솔에 IAM 사용자·역할로 로그인 → Agent Space의 **Operator App** 탭 → **Admin access**. 일회용 로그인 URL로 Web App이 열리고 `DevOpsAgentRole-WebappAdmin-my-ops-space` 역할이 쓰입니다. | 관리자의 초기 설정 |
| `idc` | IAM Identity Center로 로그인. 사용자·그룹을 Agent Space에 추가해야 합니다. MFA 가능. | **운영 환경 권장** |
| `idp` | 회사 OIDC IdP(Okta 등)로 로그인 후 Web App으로 돌아옵니다. IdP가 Refresh Token을 발급해야 합니다. | 외부 IdP 사용 시 |

- IAM 방식에서 Web App을 여는 IAM 주체에게는 `aidevops:CreateOneTimeLoginSession`이 필요합니다(`AIDevOpsAgentFullAccess`에 포함).
- 운영자 역할에는 `AIDevOpsOperatorAppAccessPolicy`가 붙어 있고, `AgentSpaceId` 태그 조건으로 해당 Agent Space에만 권한이 한정됩니다.
- 세션은 만료됩니다. 만료되면 콘솔의 Operator App 탭에서 다시 **Operator Web App** 링크로 들어갑니다. 세션 시간은 문서에 따라 8시간 또는 30분으로 달리 적혀 있어 확인하지 못했습니다.
- 403이 나면 관리형 정책 누락, 세션 만료, Agent Space에 추가되지 않은 사용자가 주된 원인입니다.
- 회사 사용자에게 공유하려면 IAM 대신 `idc` 또는 `idp`로 전환하세요(`aws devops-agent update-operator-app-idp-config` 등).

### 이 repo의 로컬 Chat UI와의 차이

| | 운영자 Web App | 로컬 Chat UI (`./run_local.sh`) |
|---|---|---|
| 주소 | `*.aidevops.global.app.aws` | `http://127.0.0.1:8501` |
| 인증 | 위 IAM / Identity Center / IdP | 없음. **로컬 PC의 AWS 자격 증명**(SigV4)으로 API 호출, `127.0.0.1`만 바인딩 |
| 기능 | 조사, 토폴로지, 권장 사항, Knowledge, Artifact 패널 | Chat만 |

## Entra-ID 인증

운영자 Web App을 Microsoft Entra ID 로그인으로 보호하려면 인증 방식을 외부 OIDC IdP(`--auth-flow idp`)로 설정합니다. Entra ID는 문서가 예시로 드는 provider입니다. **2026-12-15에 이 Space에 적용했고**(`iam`과 `idp` 동시 활성), 아래는 절차와 확인 내용입니다. 출처: [External IdP 인증 설정](https://docs.aws.amazon.com/devopsagent/latest/userguide/aws-devops-agent-security-setting-up-external-identity-provider-idp-authentication.html)

> 확인 수준: `enable-operator-app` 호출과 `get-operator-app` 결과는 직접 실행해 확인했습니다. **Entra 브라우저 로그인은 2026-12-16에 사용자가 성공을 확인했습니다**(ai-portal과 같은 Entra 앱에 Redirect URI를 추가한 뒤). 다만 `iam`을 끈 상태나 사용자 할당 제한은 시험하지 않았습니다.

### 왜 로그인 화면 없이 열렸나

`iam` 방식에서는 AWS 콘솔의 **Admin access**가 일회용 로그인 세션을 만들어 브라우저에 남깁니다. 그 세션이 살아 있으면 Web App과 `/chat/…` URL이 로그인 없이 열립니다. URL만 아는 다른 사람이 열 수 있다는 뜻이 아닌지는 시크릿 창에서 같은 URL을 열어 직접 확인하세요(이 문서 작성 시 시험하지 않았습니다).

### 인증 방식 선택

| 방식 | Entra ID와의 관계 | 비고 |
|---|---|---|
| `idp` (OIDC) | Entra 앱을 직접 등록해 연결 | **가장 단순.** 이 섹션의 절차 |
| `idc` (Identity Center) | Entra를 Identity Center의 외부 IdP로 연동한 뒤 사용 | Identity Center를 새로 켜야 함. us-east-1에는 인스턴스가 없음(다른 리전은 미확인) |

### 1. Entra 앱 등록

1. Entra 관리 센터에서 앱을 등록하고 **Application (client) ID**와 **Directory (tenant) ID**를 기록합니다.
2. **Certificates & secrets**에서 client secret을 만들고 **값**을 바로 복사합니다(다시 볼 수 없음). 만료일이 있으므로 갱신 일정을 정해 두세요.
3. **Authentication → Add a platform → Web**(SPA가 아님. secret을 쓰는 흐름입니다)을 선택하고 Redirect URI를 넣습니다.

   | 항목 | 값 |
   |---|---|
   | Redirect URI | `https://<agentSpaceId>.aidevops.global.app.aws/authorizer/idp/callback` |
   | 로그아웃 URI (선택) | `https://<agentSpaceId>.aidevops.global.app.aws/authorizer/welcome` |

   현재 Space는 `<agentSpaceId>` = `b7c38085-9c43-442f-a23d-cedd5a98b00d`입니다.
4. 접근을 제한하려면 Entra의 엔터프라이즈 앱에서 **할당된 사용자만 허용**하도록 설정합니다. Ops Agent는 그룹 claim을 쓰지 않으므로 그룹 claim은 추가하지 않습니다. Ops Agent 쪽에서 사용자별로 제한하는 방법은 문서에서 확인하지 못했습니다.

### 2. Issuer URL

`https://login.microsoftonline.com/<TENANT_ID>/v2.0` 형식으로 보입니다. 토큰의 `iss` 값과 **정확히 같아야** 하는데, 이 형식은 문서 요약본에 명시되지 않았고 AWS의 Entra 예제에서 가져온 값입니다. 적용 전에 원문에서 확인하세요.

### 3. Operator App을 idp로 켜기

**`iam`과 `idp`는 동시에 켜져 있을 수 있습니다.** 2026-12-15에 `iam`이 켜진 상태에서 `enable-operator-app --auth-flow idp`를 바로 실행해 성공했고, `get-operator-app`에 `iam`과 `idp`가 함께 나왔습니다. 그래서 먼저 비활성화할 필요가 없습니다. Issuer URL, Client ID 같은 IdP 설정은 나중에 바꿀 수 없고(**client secret만 교체 가능**), 바꾸려면 IdP를 해제하고 다시 설정해야 합니다.

```bash
REGION=us-east-1
SPACE_ID=b7c38085-9c43-442f-a23d-cedd5a98b00d

aws devops-agent enable-operator-app --agent-space-id $SPACE_ID --region $REGION \
  --auth-flow idp --provider Entra \
  --operator-app-role-arn arn:aws:iam::<ACCOUNT_ID>:role/DevOpsAgentRole-WebappAdmin-my-ops-space \
  --issuer-url "https://login.microsoftonline.com/${TENANT_ID}/v2.0" \
  --idp-client-id "$CLIENT_ID" --idp-client-secret "$CLIENT_SECRET"

# 로그인 없이 열리는 iam 방식을 끄려면 (Admin access도 함께 사라집니다)
aws devops-agent disable-operator-app --agent-space-id $SPACE_ID --region $REGION --auth-flow iam
```

- `disable-operator-app`은 `--auth-flow`가 필요합니다. 없이 호출하면 `Auth flow must be one of iam, idc, idp` 오류가 납니다.
- `--provider`의 예시 값은 `Entra`, `Okta`, `Google`입니다. 응답에는 `entra`로 표시됩니다.
- client secret은 셸 기록과 채팅에 남기지 마세요. 환경변수나 Secrets Manager에서 읽어 오세요.
- 응답의 `idp` 블록(`issuerUrl`, `clientId`, `operatorAppRoleArn`, `provider`)과 `get-operator-app`으로 설정을 확인합니다.

### ai-portal과 같은 Entra 앱으로 설정한 경우

[ai-portal](../ai-portal)은 Cognito가 Entra ID를 OIDC IdP로 federation합니다(`ENTRA_CLIENT_ID`, `ENTRA_CLIENT_SECRET`, `ENTRA_OIDC_ISSUER`). 이 Space는 같은 Entra 앱(같은 tenant, 같은 Client ID)을 **Cognito 없이 직접** 연결했습니다.

- 같은 앱을 쓰므로 ai-portal에 로그인하는 사용자가 그대로 들어올 수 있습니다. 반대로 Entra 앱의 사용자 할당을 바꾸면 **두 서비스에 함께 영향**이 갑니다.
- **Entra 앱 등록에 Redirect URI(Web)를 추가해야 합니다.** 기존 `https://<COGNITO_DOMAIN>/oauth2/idpresponse`는 그대로 두고 아래를 더합니다. 추가 전에는 `AADSTS50011`(redirect URI 불일치) 오류가 납니다.
  - `https://b7c38085-9c43-442f-a23d-cedd5a98b00d.aidevops.global.app.aws/authorizer/idp/callback`
- client secret이 만료되면 ai-portal과 이 Space가 함께 막힙니다. 교체 시 `update-operator-app-idp-config`도 같이 실행하세요.

#### 문제 해결: `AADSTS50011`

로그인하려는 Entra 앱에 Web Redirect URI가 없을 때 나는 오류입니다. 메시지의 `redirect URI`와 `application '<client id>'`를 그대로 확인하세요.

- 오류 메시지의 **application ID와 같은 앱**에 URI를 추가해야 합니다. 같은 이름의 앱 등록이 여러 개 있으면 다른 앱(예: 이 repo에서 겪은 `1b0e0f08-…`)에 추가하고도 같은 오류가 납니다. 실제로 ai-portal이 쓰는 앱은 `aws cognito-idp describe-identity-provider --provider-name EntraID`의 `client_id`로 확인할 수 있습니다.
- 플랫폼은 **Web**이어야 하고(SPA 아님), 끝에 `/`나 공백이 없어야 합니다.
- 앱이 실제로 보내는 값은 `curl -sI https://<agentSpaceId>.aidevops.global.app.aws/authorizer/idp/login`의 `location` 헤더에서 `redirect_uri`로 볼 수 있습니다.

### 4. 확인과 운영

- 시크릿 창에서 Web App URL을 열어 Entra 로그인으로 이동하는지 확인합니다.
- secret 교체(만료 전에 수행):

  ```bash
  aws devops-agent update-operator-app-idp-config \
    --agent-space-id $SPACE_ID --region us-east-1 --idp-client-secret "$NEW_SECRET"
  ```

  콘솔에서는 **Access** 탭 → **External Identity Provider Configuration** → **Rotate client secret**입니다.
- 세션은 최대 8시간이고 설정으로 바꿀 수 없습니다. OIDC refresh token으로 자동 갱신되므로 IdP가 Refresh Token을 발급해야 합니다.
- 역할: `AIDevOpsOperatorAppAccessPolicy`가 붙은 역할을 사용자가 가정하며, `AgentSpaceId` 태그 조건으로 해당 Space에만 한정됩니다.

### 확인하지 못한 것

- `iam`을 끌 때 기존 대화 이력·`/chat/…` URL에 미치는 영향
- 현재 역할 `DevOpsAgentRole-WebappAdmin-my-ops-space`의 신뢰 정책이 IdP 방식에도 맞는지(`iam`용으로 `sts:TagSession`을 넣어 만들었음)
- Entra에서 필요한 claim(문서 요약본에는 없음)
- 두 방식이 동시에 켜진 상태에서 사용자가 어느 로그인으로 들어가게 되는지



## 접근 제한

"이 agent를 VPC로 접근 제한할 수 있는가"에 대한 검토 결과입니다. **운영자 Web App(브라우저)을 VPC나 IP로 제한한다는 문서 근거는 찾지 못했습니다.** 제한할 수 있는 것은 API 호출 경로와 인증 쪽입니다. 이 섹션은 검토 결과이며 **아직 어떤 제한도 적용하지 않았습니다.** (2026-12-16 기준, 출처: [VPC endpoints (PrivateLink)](https://docs.aws.amazon.com/devopsagent/latest/userguide/aws-devops-agent-security-vpc-endpoints-aws-privatelink.html), [Privately hosted tools](https://docs.aws.amazon.com/devopsagent/latest/userguide/configuring-integrations-and-knowledge-connecting-to-privately-hosted-tools.html))

### 접속 경로별 정리

| 접속 경로 | VPC 제한 | 근거 |
|---|---|---|
| **운영자 Web App** (`*.aidevops.global.app.aws`) | **불확실, 문서에 없음** | PrivateLink 대상은 `aidevops`, `aidevops-dataplane`, `event-ai` 세 가지뿐이고 웹 앱 도메인은 없습니다. 소스 IP 제한 방법도 찾지 못했습니다. |
| **API 호출** (`create_chat`, `send_message`, 로컬 UI 등) | **가능** | VPC 인터페이스 엔드포인트(PrivateLink)가 있습니다. |
| **Agent → 사내망 도구** (outbound) | 가능 | Private Connection(VPC Lattice). 방향이 반대라 접속 제한과는 무관합니다. |

### VPC 인터페이스 엔드포인트

| 용도 | 서비스 이름 |
|---|---|
| 제어 평면 API | `com.amazonaws.<region>.aidevops`, `cp.aidevops.<region>.api.aws` |
| 런타임(데이터 평면) | `com.amazonaws.<region>.aidevops-dataplane`, `dp.aidevops.<region>.api.aws` |
| 웹훅 이벤트 | `event-ai.<region>.api.aws` |

- us-east-1에서 `aws ec2 describe-vpc-endpoint-services`로 `com.amazonaws.us-east-1.aidevops`와 `com.amazonaws.us-east-1.aidevops-dataplane`이 실제로 조회됨을 확인했습니다. 나머지 이름은 문서 기준이며 조회하지 않았습니다.
- 생성은 표준 EC2 명령입니다. 이 명령은 문서에서 복사한 것이 아니라 일반 문법으로 작성했고 실행해 보지 않았습니다.

  ```bash
  aws ec2 create-vpc-endpoint --vpc-endpoint-type Interface \
    --vpc-id <VPC_ID> --subnet-ids <SUBNET_ID> --security-group-ids <SG_ID> \
    --service-name com.amazonaws.us-east-1.aidevops --region us-east-1
  ```

- **엔드포인트를 만들어도 인터넷 경로가 자동으로 막히지 않습니다.** "이 VPC에서 온 요청만" 허용하려면 사용자·역할 정책에 `aws:SourceVpc` 또는 `aws:SourceVpce` 조건을 따로 걸어야 합니다. 이 서비스가 해당 조건 키를 지원하는지는 문서로 확인하지 못했고 시험하지 않았습니다.
- 문서에 나오는 조건 키는 서비스 주체 신뢰 정책의 `aws:SourceAccount`, `aws:SourceArn`(confused deputy 방지), 운영자 역할의 `aws:PrincipalTag/AgentSpaceId`뿐입니다.

### Web App은 왜 제한하기 어려운가

- 2026-12-15에 `curl`로 확인했을 때 로그인 없이 `/`와 임의의 `/chat/…`가 같은 정적 HTML을 `200`으로 반환했습니다(S3+CloudFront). 페이지 자체는 네트워크로 막을 수 없고, 막을 수 있는 것은 그 뒤의 API 호출과 로그인입니다.
- 웹 앱이 쓰는 API가 PrivateLink를 지나가는지는 문서에 없습니다. 웹 앱을 사내망 전용으로 만들려면 AWS Support나 계정팀에 먼저 확인하세요.

### Private Connection은 접속 제한이 아닙니다

`create-private-connection`(`aws devops-agent private-connection` 계열)은 **Agent가 VPC 안의 도구로 나가는 방향**입니다. 사내 MCP 서버, 자체 호스팅 Grafana·Splunk, GitHub Enterprise Server 같은 곳에 인터넷 노출 없이 접근하게 해 줍니다.

- VPC Lattice를 쓰며, VPC·서브넷·보안 그룹을 주면 서비스가 관리하는 Resource Gateway(`aidevops-<name>`)를 만들고 대상 IP·DNS와 포트로 라우팅합니다.
- VPC 안에서만 풀리는 호스트명은 `dnsResolution: IN_VPC`로 지정합니다. 포트 범위는 생성 후 바꿀 수 없습니다.
- 반대 방향(사내 도구 → Ops Agent, 예: 웹훅)은 위 `event-ai` 인터페이스 엔드포인트로 AWS 네트워크 안에서 처리됩니다.

### 현실적인 제한 방법

| 우선순위 | 방법 | 비고 |
|---|---|---|
| 1 | **`iam` 방식 끄기** | `aws devops-agent disable-operator-app --agent-space-id <ID> --auth-flow iam --region us-east-1`. 이 경로는 AWS 콘솔 IAM 로그인으로 들어오므로 Entra 제한을 우회합니다. 끄면 콘솔의 Admin access도 사라집니다. |
| 2 | **Entra 접근 제어** | 엔터프라이즈 앱을 **할당된 사용자만 허용**으로 두고, 조건부 액세스로 허용 네트워크·준수 기기를 요구합니다. VPC 제한에 가장 가까운 현실적인 대안입니다. Entra 측 기능이며 이 세션에서는 시험하지 않았습니다. |
| 3 | **API 경로 VPC 제한** | `aidevops` / `aidevops-dataplane` 인터페이스 엔드포인트 + 엔드포인트 정책 + `aws:SourceVpc` 조건. 로컬 UI·사내 포털의 `send_message` 경로에 해당하며 조건 키 지원은 시험이 필요합니다. |

- **Entra 앱을 ai-portal과 공유**하므로 사용자 할당과 조건부 액세스를 바꾸면 ai-portal에도 영향이 갑니다. 앱을 분리하려면 새 Entra 앱 등록과 Redirect URI, client secret이 필요합니다.
- 로컬 Chat UI(`./run_local.sh`)는 `127.0.0.1`만 바인딩하고 로컬 PC의 AWS 자격 증명으로 SigV4 호출합니다. 네트워크 제한은 그 자격 증명의 IAM 정책과 API 경로에서 정해집니다.

### 확인하지 못한 것

- 웹 앱의 API 호출이 PrivateLink를 통과하는지, 웹 앱 도메인을 사설 경로로 제한할 수 있는지
- 이 서비스가 `aws:SourceVpc`, `aws:SourceVpce`, `aws:SourceIp` 조건 키를 평가하는지
- `iam`을 끈 뒤 Entra 로그인이 계속 되는지, 기존 `/chat/…` URL과 대화 이력이 유지되는지
- Entra 조건부 액세스가 이 앱의 OIDC 흐름에 의도대로 적용되는지

## Actions role (Directed actions)

콘솔의 **Ops Agent actions role**(선택)입니다. 에이전트가 이 계정의 리소스를 **변경**할 때 가정하는 IAM 역할입니다. 문서에서는 이 기능을 **directed actions**, 역할을 **elevated IAM role**이라고 부릅니다. 출처: [Directed actions](https://docs.aws.amazon.com/devopsagent/latest/userguide/working-with-devops-agent-working-with-directed-actions.html) (2026-12-16에 요약본으로 확인했고 전체 원문은 열지 못했습니다)

### 읽기 역할과 무엇이 다른가

| | Agent Space 역할 (조회) | Actions 역할 (변경) |
|---|---|---|
| 이름 | `DevOpsAgentRole-AgentSpace-my-ops-space` | `DevOpsAgentRole-Actions-my-ops-space` |
| 권한 | AWS 관리형 `AIDevOpsAgentAccessPolicy` + AgentCore 읽기 | **직접 쓰는** 최소 권한 정책 |
| 용도 | 조사·조회 | 서비스 재시작, 용량 변경 같은 변경 작업 |
| 필수 | 필수 | **선택.** 없으면 변경 작업이 불가 |
| API 필드 | `assumableRoleArn` | `agentElevatedRoleArn` (`agentElevatedRoleArnStatus`: `valid` / `invalid` / 검증 중) |

### 안전 장치 (모두 겹쳐서 적용)

- **기본은 꺼져 있습니다.** 역할을 등록해도 Agent Space의 **Configuration 탭에서 directed actions를 켜기 전에는 효력이 없습니다**(콘솔 문구: "it won't take effect until you enable agent actions").
- **작업마다 운영자 승인**이 필요합니다. 승인한 사람은 CloudTrail에 `sourceIdentity`로 남습니다.
- 에이전트는 **지원 목록에 있는 작업만** 실행합니다. 역할에 권한을 더 줘도 목록 밖 작업(예: 보안 그룹 인그레스 추가, S3 버킷 정책·IAM 변경)은 실행되지 않는다고 문서가 설명합니다.
- 역할의 권한 정책은 **상한선**입니다. 실행 시에는 승인된 작업으로 좁힌 세션 정책이 추가로 걸립니다.
- 주의: 에이전트를 조작할 수 있는 사람은 그 작업도 승인할 수 있습니다. 승인이 공격자를 막는 장치는 아니므로 권한 정책을 좁게 유지하세요.

### 만든 역할

2026-12-16에 만들어 연결했습니다. 연결 후 `get-association`의 `agentElevatedRoleArnStatus`가 `valid`였습니다.

**신뢰 정책**: 서비스 주체 `aidevops.amazonaws.com`에 `sts:AssumeRole`, `sts:SetSourceIdentity`, `sts:TagSession` 세 가지를 모두 허용하고, 이 계정(`aws:SourceAccount`)과 **이 Agent Space 하나**(`aws:SourceArn`)로 한정합니다. 읽기 역할은 `agentspace/*`지만 변경 역할은 Space 하나로 좁혔습니다.

**권한 정책** (`AllowAppEcsActions`):

| 허용 | 대상 |
|---|---|
| `ecs:UpdateService` | `cluster-for-agentic-work`의 `service-for-agentic-work` **한 서비스만** (재시작·desired count 변경) |
| `ecs:DescribeServices`, `ecs:DescribeTasks`, `ecs:ListTasks` | `*` (읽기) |

IAM 시뮬레이션에서 `ecs:UpdateService`만 `allowed`였고 `ecs:DeleteService`, `ecs:DeleteCluster`, `ec2:TerminateInstances`, `iam:CreateUser`, `s3:DeleteBucket`은 `implicitDeny`였습니다.

권한을 일부러 작게 시작했습니다. 에이전트가 필요하다고 알려 오는 작업을 하나씩 추가하세요. 다만 이 역할에 `*` 권한을 주지 마세요. 상한선이 곧 에이전트가 할 수 있는 최대 범위입니다.

### 켜는 방법

역할은 만들었지만 **directed actions는 아직 켜지 않았습니다.**

1. Ops Agent 콘솔 → `my-ops-space` → **Configuration** 탭 → **Edit**
2. directed actions(agent actions)를 켭니다. 콘솔 문구는 확인하지 못했습니다.
3. 채팅에서 "service-for-agentic-work를 재시작해 줘"처럼 요청하면 승인 요청이 뜹니다.

`UpdateAgentSpace` API에는 이를 켜는 필드가 없고(`name`, `description`, `locale`, `preferences`, `awsSourceMode`뿐) 모델의 `elevatedActionsEnabled`도 찾지 못했습니다. 그래서 **콘솔에서 켜는 것으로 봅니다.** 다른 AWS 계정에도 적용하려면 계정 연결의 Edit 화면에서 역할을 등록합니다.

### installer로 만들기

```bash
python3 installer.py --actions-role   # 역할 생성 + agentElevatedRoleArn 등록 (기본은 꺼짐)
```

- 역할 정책은 `actions_permission_policy`에서 정의합니다. 대상은 `--app-name`의 ECS 서비스(`service-for-<app>`)입니다.
- 재실행해도 이미 등록되어 있으면 건너뜁니다. `uninstaller.py`는 이 역할도 지웁니다(역할 이름은 `DevOpsAgentRole-Actions-<space>`).

### 확인하지 못한 것

- directed actions를 켜는 정확한 콘솔 메뉴와 `elevatedActionsEnabled`를 API로 바꾸는 방법
- 신뢰 정책 JSON은 문서 요약본의 설명(세 액션, 계정·Space 조건)으로 재구성했습니다. 원문과 대조한 것은 아니지만 AWS가 `agentElevatedRoleArnStatus`를 `valid`로 판정했습니다.
- 실제 변경 작업(예: 서비스 재시작)이 승인 후 성공하는지는 시험하지 않았습니다.
- 에이전트의 지원 작업 목록 전체

## AWS Ops Agent for FinOps

### AWS Ops Agent for FinOps란?

AWS Ops Agent for FinOps(구 AWS FinOps Agent)는 **비용·사용량·절감 기회를 다루는 FinOps 전문 Frontier Agent**입니다. 비용을 모니터링하고, 이상 징후를 조사하며, 계정(또는 Organizations 전체)에서 절감 기회를 찾습니다. Amazon Bedrock 기반이며, 프리뷰라 내용이 바뀔 수 있습니다.

출처: [What is AWS Ops Agent for FinOps](https://docs.aws.amazon.com/finops-agent/latest/userguide/what-is.html), [AWS News Blog](https://aws.amazon.com/blogs/aws/aws-ops-agent-for-finops-preview-analyze-costs-across-your-organization-in-aws-organizations-and-ask-cost-questions-from-aws-ops-agent/)

사용 방법은 두 가지입니다.

| 방식 | 설명 |
|---|---|
| FinOps 전용 콘솔·웹 앱 | FinOps agent space를 만들고, 채팅·자동화·정기 리포트·Jira/Slack 연동을 직접 사용 |
| Ops Agent Specialist | Ops Agent Agent Space에 FinOps Specialist를 붙여, 인시던트·배포 중 같은 채팅에서 비용 질문 |

주요 기능은 다음과 같습니다.

- **자연어 비용 질의**: 워크로드·서비스 비용을 Cost and Usage 데이터로 답변
- **이벤트 기반 조사**: Cost Anomaly Detection·Budgets 알림을 받아 조사 리포트를 Jira/Slack으로 전달
- **정기 비용 리포트**: 일/주/월 등으로 HTML·PDF·PPT 형식 리포트 스케줄
- **최적화 기회 한곳 모음**: Cost Optimization Hub·Compute Optimizer 권장 사항을 요약해 Jira 티켓으로 전달
- **Organizations 전역 조회**: 관리 계정 또는 delegated administrator에서 org 전체 비용·사용량 읽기(신규 계정 자동 포함)
- **Data Hub 리소스 단위 귀속**: 파이프라인 없이 리소스·팀 단위 비용 귀속과 unit cost 추적
- **Context files·memory**: 조직 태깅 규칙·팀 구조 등을 올려 답변에 반영하고 세션 간 선호를 기억

에이전트 범위는 **계정 범위(account-scoped)** 또는 **조직 범위(organization-wide)**입니다. 조직 범위는 `AWSServiceRoleForFinOpsAgent` 서비스 연결 역할을 쓰며, 계정 범위는 고객이 만든 agent role로 Cost Explorer 등을 호출합니다. 시작은 us-east-1에서 FinOps 콘솔의 생성 마법사로 agent space를 만드는 것입니다([Creating an agent](https://docs.aws.amazon.com/finops-agent/latest/userguide/creating-an-agent.html)).

이 repo에서는 Ops Agent Agent Space에 Specialist로 연결해 씁니다. 아래가 그 절차입니다.

### FinOps Specialist 연결

AWS Ops Agent for FinOps(비용 전문 agent)를 Agent Space의 **Specialist**로 붙이면, 장애·배포 작업 중 같은 채팅에서 "이 서비스 비용이 얼마야?"를 물을 수 있습니다. 프리뷰이며 내용이 바뀔 수 있습니다. 출처: [FinOps specialist](https://docs.aws.amazon.com/devopsagent/latest/userguide/specialists-finops.html), [Specialists](https://docs.aws.amazon.com/devopsagent/latest/userguide/working-with-devops-agent-specialists-index.html)

#### Specialist는 무엇인가

Skill도, 직접 호출하는 별도 agent도 아닙니다. **AWS가 관리하고 업데이트하는 도메인 전문 agent**이며, 해당 도메인 질문이 오면 Ops Agent가 자동으로 질문을 넘기고 답을 받아 자기 답변에 씁니다.

| 구분 | Skill | Custom Agent | Specialist |
|---|---|---|---|
| 정체 | 사용자가 쓰는 지침서(`SKILL.md`) | 사용자가 만드는 프롬프트·도구 묶음 | AWS가 관리하는 agent |
| 호출 | 에이전트가 필요할 때 로드 | Trigger 또는 지정 실행 | 도메인 질문이면 **자동 위임** |
| 동작 범위 | Ops Agent 안 | Ops Agent 안 | 별도 FinOps agent space로 질문 전달 |

- 사용 가능한 Specialist: Networking(프리뷰), FinOps(프리뷰), Well-Architected optimization.
- 답변은 **FinOps agent space의 권한**으로 만들어집니다. Specialist는 AWS 리소스를 변경하지 않습니다.
- 따라서 **FinOps agent space가 먼저 있어야** 합니다. Ops Agent가 대신 만들어 주지 않습니다.

#### 요건과 제약

| 항목 | 내용 |
|---|---|
| 리전 | Agent Space가 **us-east-1** (프리뷰) |
| 계정·리전 | FinOps agent space는 Agent Space와 **같은 계정, 같은 리전** |
| 연결 수 | Agent Space 하나는 FinOps agent space **하나**에만 연결. 여러 Agent Space가 같은 FinOps agent space를 공유하는 것은 가능 |
| 지원 범위 | Preview에서는 **채팅만**. 자동화, 정기 리포트, 컨텍스트 파일은 FinOps 웹 앱에서 설정 |
| Slack·Jira | Ops Agent와 FinOps가 **서로 별개**라 각각 연동 |
| 고객 관리형 KMS | 사용 가능. FinOps 대화는 KMS가 아닌 서비스 관리형 키로 저장 |
| 삭제 | Specialist를 제거해도 FinOps agent space는 삭제되지 않음 |

#### 필요한 IAM 권한

Specialist를 추가·제거하는 IAM identity(관리자)에게 필요합니다. `AIDevOpsAgentFullAccess` 관리형 정책에 앞의 세 가지가 포함됩니다.

```text
aidevops:ListAssociations
aidevops:AssociateService
aidevops:DisassociateService
finops-agent:ListAgentSpaces     # FinOps 전용: 콘솔 목록 조회
finops-agent:GetAgentSpace       # FinOps 전용: 선택한 space 읽기 확인
```

#### 연결 순서

1. **FinOps agent space 만들기** (us-east-1, 같은 계정)
   - AWS Ops Agent for FinOps 콘솔에서 **계정 범위** 에이전트를 **자동 역할** 옵션으로 만듭니다. ([Creating an agent](https://docs.aws.amazon.com/finops-agent/latest/userguide/creating-an-agent.html))
   - FinOps 웹 앱에서 간단한 비용 질의로 먼저 확인하고, Context files로 태깅 규칙과 팀 구조를 알려 줍니다.
2. **Specialist 추가** (기존 Agent Space)
   1. [Ops Agent 콘솔](https://console.aws.amazon.com/devops-agent/)에서 Agent Space를 열고 **Capabilities** 탭을 선택합니다.
   2. **Specialists** 섹션의 **AWS Ops Agent for FinOps** 행에서 **Add**를 선택합니다.
   3. FinOps agent space가 없으면 **Create new**로 만들고, 대화상자로 돌아와 **Refresh**를 누릅니다.
   4. **FinOps agent space**를 고르고 **Add**를 선택합니다.
   5. 상태가 **Pending**에서 **Active**로 바뀌면 사용할 수 있습니다. **Broken**이면 상태를 눌러 원인을 보고 **Retry**합니다.
3. Agent Space를 새로 만드는 중이라면 생성 마법사의 **Specialists** 섹션에서 **AWS Ops Agent for FinOps**를 선택해도 됩니다.
4. **확인**: 운영자 Web App이나 로컬 UI에서 "service-for-agentic-work 비용이 얼마야?"와 "ECS가 정상이야?"를 한 대화에서 묻습니다.

변경은 Specialists 행 선택 → **Edit** → 다른 FinOps agent space 선택 → **Save**, 제거는 행 선택 → **Remove**입니다.

#### 코드(installer)로는 연결하지 않습니다

2026-12-15 기준 AWS CLI 2.43.7과 boto3 1.44.19의 `devops-agent` 도움말·모델에서 FinOps나 specialist 전용 API를 찾지 못했습니다. 문서는 Specialist 추가에 `aidevops:AssociateService` 권한이 필요하다고만 적고 `serviceId` 값은 밝히지 않습니다. 그래서 [installer.py](installer.py)는 이 단계를 자동화하지 않으며 **콘솔에서 직접 연결**합니다. 값이 공개되면 `associate-service`로 자동화할 수 있는지 확인하세요. FinOps 사용자 가이드에도 API·CLI·CloudFormation 언급이 없고, botocore 1.45.0(2026-12-15 기준 최신)의 `devops-agent` 모델 `ServiceId` 목록에 FinOps가 없습니다(`remoteagent`, `agentspace` 등은 FinOps와의 관계가 문서에 없어 시험하지 않았습니다).

#### 권장 시작 순서

1. us-east-1의 FinOps 콘솔에서 계정 범위 에이전트를 자동 역할로 만듭니다.
2. FinOps 웹 앱에서 간단한 비용 질의를 해 보고 Context files를 올립니다.
3. Slack이나 Jira를 연동하고, Cost Anomaly 이벤트 자동화와 주간 리포트 스케줄을 FinOps 웹 앱에서 설정합니다.
4. 여러 계정을 봐야 하면 조직 전체 에이전트로 확장합니다.
5. 이미 Ops Agent를 쓰고 있다면 위 순서로 FinOps Specialist를 연결합니다.

---

## 설치·삭제 스크립트

이 repo의 `installer.py` / `uninstaller.py`는 위 CLI 온보딩을 boto3로 옮긴 것입니다. Agent Space 이름(`space_name`)은 `my-ops-space`이고, 감시는 계정 전체입니다. `agentic-work`는 skill이 안내하는 앱 이름(`--app-name`)일 뿐 Space 이름이 아닙니다. Agent Space 리전(`region`)은 us-east-1, 앱 탐색 리전(`app_region`)은 us-west-2입니다.

```bash
python3 installer.py --dry-run      # 리소스 탐색·계획만 출력 (생성 없음)
python3 installer.py                # IAM 역할 2개, Agent Space, 운영자 앱, skill
python3 installer.py --daily-check  # 추가: 하루 1회 자동 점검 (자동 실행·과금)
python3 uninstaller.py --dry-run    # 삭제 대상 확인
python3 uninstaller.py              # 확인 후 삭제 (--yes, --keep-roles 옵션)
```

설치 단계(모두 멱등):

1. Agent Space 역할 `DevOpsAgentRole-AgentSpace-my-ops-space`
2. 운영자 앱 역할 `DevOpsAgentRole-WebappAdmin-my-ops-space`
3. Agent Space `my-ops-space` 생성 (`standalone`, `--space-name`으로 변경)
4. 이 계정을 `monitor`로 연결·검증
5. 운영자 앱 활성화(IAM)
6. skill `agentic-work-operations` 등록 (ECS/AgentCore/Lambda/로그를 설치 시점에 기록)
7. (선택 `--daily-check`) 커스텀 에이전트 + 일 1회 트리거 — **기본 꺼짐**

삭제 순서: 트리거 → asset → 운영자 앱 비활성화 → Agent Space → IAM 역할 → 로컬 `config.json`.  
Agent Space를 지우면 **대화·조사 이력이 복구되지 않습니다.** UI 서버는 삭제 전에 종료하세요.

- asset에는 installer가 만든 skill 외에 서비스가 자동 생성한 샘플 skill, memory(`overview`, `components/*`), artifact도 있어 함께 삭제됩니다. `memory_store`는 삭제 시 `ValidationException`이 나지만 Space 삭제로 함께 정리됩니다.
- 리전을 바꿀 때(예: us-west-2 → us-east-1)는 **기존 리전에서 `uninstaller.py`를 먼저** 실행하고, `installer.py`의 `region`을 바꾼 뒤 설치합니다. `uninstaller.py`는 `region`과 `config.json`의 `space_name`(없으면 `my-ops-space`)을 기준으로 지우므로 리전을 바꾸기 전에 실행해야 합니다. 같은 이름의 IAM 역할을 다시 만들므로 순서를 지켜야 합니다.
- FinOps Specialist 연결은 콘솔에서 하므로 installer가 만들지 않으며, Space를 삭제하면 연결도 함께 사라집니다. FinOps agent space는 삭제되지 않습니다.

---

## Chat으로 사용하기

Chat을 쓰는 방법은 여러 가지입니다.

| 방법 | 개발 | 용도 |
|---|---|---|
| Ops Agent Web App Chat | 없음 | 운영자 기본 UI (Artifact 패널 포함) |
| Slack 양방향 | 없음 | 팀 채널에서 `@AWS DevOps Agent`로 요청 (비공개 채널) |
| 이 repo 로컬 Chat UI | 있음 | agentic-work 앱과 같은 모양의 로컬 화면 |
| SendMessage API / A2A·MCP | 있음 | 사내 포털·다른 에이전트·IDE 연동 |

### 로컬 Chat UI (`application/`)

```bash
./run_local.sh      # 프런트 빌드 → 8501 점유 프로세스 정리 → 서버 실행
# http://localhost:8501/
```

수동 실행:

```bash
cd application
python3.13 -m pip install -r requirements.txt
(cd web && npm install && npm run build)
python3.13 run.py
```

- Agent Space ID: `config.json`(installer 기록) 또는 `OPS_AGENT_SPACE_ID`
- 개발 모드: `run.py` 실행 중 `cd web && npm run dev` (5173 → `/api`를 8501로 프록시)
- **로컬 전용**: `127.0.0.1`만 바인딩(`--allow-remote` 없으면 거부), Host/Origin/CSRF 검증, CSP, Markdown만 렌더링

흐름: `create-chat` → `send-message` 이벤트 스트림을 SSE로 중계 → 토큰 단위 출력.

스트림 블록(`contentBlockStart.type`) 처리:

| type | UI |
|---|---|
| `thinking`, `thinking_duration` | 접힌 "사고 과정" |
| `text` | 진행 멘트(최종 답변으로 대체) |
| `load_skill`, `tool_summary` | 제목만 "단계"로 표시 (JSON 숨김) |
| `final_response` | 본문 |
| `context_usage`, `chat_title` | 숨김 |

### 자체 UI를 만들 때 (요약)

- 브라우저에서 Ops Agent API를 직접 호출하지 말고 **백엔드 프록시(SigV4)** 를 두세요.
- `CreateChat` → `SendMessage`(스트림). `modelTier`: `fast` / `balanced`(기본) / `smart`
- ALB idle timeout은 300초 이상, heartbeat를 그대로 전달하세요.
- 메시지는 최대 32,768자입니다.

---

## 대화 히스토리 (short-term memory)

**`maxHistoryTurns`, `memoryWindow` 같은 short-term memory 설정은 없습니다.** Chat 대화(`executionId`) 안에서 히스토리가 자동으로 유지되고, 길어지면 서비스가 알아서 요약합니다.

| 구분 | 동작 |
|---|---|
| Short-term (대화 히스토리) | 같은 Chat(`executionId`)에 이어 보내면 이전 메시지가 컨텍스트로 유지됨 |
| 리셋 | `create_chat`으로 **새 대화**를 만들면 이전 컨텍스트는 가져오지 않음 |
| 길어질 때 | 컨텍스트 한도에 맞게 **서비스가 자동 요약** (사용자 설정 없음) |
| Long-term | Memories / Memory store (대화와 별개, 환경 지식) |

히스토리는 Agent Space 단위로 격리됩니다. Web App에서는 New session으로 새 대화를 시작하고, History에서 이전 대화를 이어가며, Archive로 읽기 전용으로 보관할 수 있습니다.

### 같은 대화 유지 (히스토리 유지)

```python
# 같은 execution_id로 보내면 이전 질문이 컨텍스트에 포함됨
ops.send_message(
    agentSpaceId=SPACE_ID,
    executionId=execution_id,  # 기존 대화
    content="그 ECS 로그도 같이 봐줘",
)
```

### 히스토리 초기화 (새 Chat)

```python
chat = ops.create_chat(agentSpaceId=SPACE_ID, userType="IAM")
execution_id = chat["executionId"]  # 이전 대화와 분리
```

### 페이지 맥락만 추가

`SendMessage`의 `context.currentPage`로 Topology / Investigation 등 현재 화면 맥락을 넘길 수 있습니다. 대화 턴 수 설정은 아닙니다.

### 히스토리 조회

```python
ops.list_journal_records(
    agentSpaceId=SPACE_ID,
    executionId=execution_id,
    limit=100,
    order="ASC",
)
```

로컬 UI는 이 API로 이전 대화를 복원합니다 (`application/server.py`의 `/api/chats/{id}/history`).

### CreateChat / SendMessage에 없는 것

- `maxHistoryTurns`, `memoryWindow`, `shortTermMemory` 같은 파라미터는 없습니다.
- 선택 가능한 관련 옵션은 `modelTier`(`fast` / `balanced` / `smart`) 정도입니다.

대화 **간에** 남길 지식은 Memories(또는 Skill)를 쓰고, 대화 **안**의 짧은 기억은 같은 `executionId`를 유지할지 / 새 Chat을 만들지로만 다룹니다.

---

## 리포트(Artifact)와 Skills

### Artifact

텍스트(Markdown), 차트, 표, 토폴로지 다이어그램을 담은 리포트를 버전으로 관리합니다.

| 방법 | 자동 |
|---|---|
| Chat 요청 ("이번 주 운영 상태 요약 리포트 만들어줘") | 아니오 |
| Custom Agent + Trigger (cron / webhook) | 예 |
| Investigation / Improvements / Review(Grader) | 예 |

Schedule Trigger는 EventBridge cron/rate이며 **UTC**입니다.  
예: 매주 월요일 09:00 KST → `cron(0 0 ? * MON *)`

### Skills

Skill은 우리 환경용 조사 절차를 담은 재사용 지침서입니다(`SKILL.md`). Chat에 매번 같은 설명을 붙일 필요가 없습니다.

- description에 증상·서비스·오류 유형을 구체적으로 적어야 에이전트가 Skill을 고릅니다(100자 이상 권장).
- Web App Knowledge → Skills에서 Create / Upload zip / GitHub Import / Catalog Browse
- CLI: `aws devops-agent create-asset --asset-type skill ...`
- installer가 등록하는 `agentic-work-operations`가 agentic-work 리소스 안내 skill입니다.

Skill("어떻게 하라")과 Memory("무엇을 알고 있다"), Custom Agent(프롬프트·도구·Skill·Memory 묶음)를 구분하세요.

---

## 비용

설정 전에 [공식 가격 페이지](https://aws.amazon.com/ops-agent/)를 다시 확인하세요.

종량제이며 **에이전트가 일하는 시간(초)** 기준입니다. 유휴 시간은 무료입니다.

| 작업 | 가격 (검색 요약) |
|---|---|
| 조사·평가·온디맨드 SRE(채팅, 커스텀 에이전트) | $0.0083 / agent-second (약 $29.88 / 시간) |
| 코드 변경 위험 분석 | 2027-02-02까지 무료, 이후 $0.0036 / agent-second |
| 코드 변경 위험 분석 + 검증 테스트 | 2027-02-02까지 무료, 이후 $0.0042 / agent-second |

- 체험 기간·월별 포함 시간(조사·채팅 등)이 있다고 안내됩니다. 계정별 자격은 콘솔에서 확인하세요.
- CloudWatch Logs Insights 등 **연결된 서비스 비용은 별도**입니다. 로그 보존이 없는 그룹을 넓게 조회하면 쿼리 비용이 커질 수 있습니다.
- `--daily-check`는 자동 실행되므로 켜기 전에 과금을 고려하세요.
- **AWS Ops Agent for FinOps는 프리뷰 기간에 무료입니다**([문서](https://docs.aws.amazon.com/finops-agent/latest/userguide/connecting-to-ops-agent.html)). FinOps Specialist를 통해 Ops Agent 채팅에서 묻는 시간은 위 Ops Agent 요금(agent-second)에 포함될 수 있습니다. 정식 출시 후 요금은 바뀔 수 있습니다.

---

## 보안 주의사항

- 연결 역할은 로그·리소스를 읽습니다. **로그에 사용자 대화·토큰이 있을 수 있습니다.**
- 에이전트 응답에 로그 내용이 인용될 수 있습니다. Slack/Teams 연동은 필요할 때만 켜세요.
- 고객 관리형 KMS는 Agent Space 생성 시 지정해야 합니다.
- 운영 환경에서는 IAM Identity Center(`--auth-flow idc`) 전환을 권장합니다.
- Access Token·OAuth secret은 Secrets Manager에 보관하세요.
- Continuum(소스 취약점 스캔)과는 목적이 다르며 비용도 별도입니다 → [../continuum](../continuum/README.md)


## 실행 결과

### Ops Agent

AWS에서 제공하는 Ops Agent로 접속합니다. 아래와 같이 토플로지를 선택합니다.

<img width="248" height="310" alt="image" src="https://github.com/user-attachments/assets/274ec7db-fe23-40a6-93a9-d2950ce1e671" />

현재 내 시스템의 토플로지를 확인할 수 있습니다.

<img width="1158" height="644" alt="image" src="https://github.com/user-attachments/assets/b82de144-b2de-486a-9cc2-9f337af5a2a4" />

특정 리소스를 선택하면 아래와 같이 상세구조를 파악할 수 있습니다.

<img width="743" height="622" alt="image" src="https://github.com/user-attachments/assets/f76673cd-126a-4bd5-ac15-326c20fa4882" />

아래와 같이 리소스, 시스템, 컨테이너, 구성 요소를 확인할 수 있습니다.

<img width="194" height="288" alt="image" src="https://github.com/user-attachments/assets/6dca4b66-4a58-46f6-aa57-b5ec40e133df" />

아티펙트를 누르면 이전에 생성했던 아티펙트를 확인할 수 있습니다.

<img width="848" height="292" alt="image" src="https://github.com/user-attachments/assets/bbd246bb-aa10-41b4-8609-cd893cb652a6" />

채팅창에 "현재 내 비용중 개선 사항을 검토하세요."라고 입력하면 FinOps specialist를 이용하여 비용에 대한 상세 리포트를 얻을 수 있습니다.

<img width="854" height="780" alt="image" src="https://github.com/user-attachments/assets/d026b25a-20e7-41ba-9708-19623b072c12" />

채팅창에 "내 리소스의 종류는 특히 agentcore runtime은 어떻게 구성되어 있나요?"라고 질문하면 시스템 현황을 파악합니다.

<img width="841" height="611" alt="image" src="https://github.com/user-attachments/assets/04df3883-ca2d-4041-a62c-40ea77c2605d" />

아래와 같이 시스템 현황을 파악할 수 있습니다.

<img width="844" height="654" alt="image" src="https://github.com/user-attachments/assets/333b315d-76af-4ebd-8aff-e28baf473045" />

ECR의 컨테이너 이미지에 대한 검사를 아래와 같이 수행합니다.

<img width="868" height="367" alt="image" src="https://github.com/user-attachments/assets/3659876d-3a1c-4248-80c0-5462b5b77aff" />

아래와 같이 수정하여야 할 정보를 확인합니다.

<img width="861" height="796" alt="image" src="https://github.com/user-attachments/assets/a466220f-2485-4503-9c81-6da55d08c0dd" />


### Ops Application 

아래와 같이 AWS Inspector를 얻어진 이슈들을 조회하고 적절한 패치를 확인할 수 있습니다. 

<img width="1229" height="918" alt="image" src="https://github.com/user-attachments/assets/10034ad1-ecc9-424e-9fcd-c95fbb61a711" />


---

## 참고

- 제품: <https://aws.amazon.com/ops-agent/>
- 사용자 가이드: <https://docs.aws.amazon.com/devopsagent/latest/userguide/>
- Vault 정리: [AWS Ops Agent 활용](https://vault.my-agentic-ai.click/s/p_jJ8bYhc1qaqD0OzKy2TCAK)
- Continuum(취약점 스캔): [../continuum](../continuum/README.md)
