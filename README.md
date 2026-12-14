# AWS Ops Agent

AWS Ops Agent(구 AWS DevOps Agent)로 시스템의 운영 상태를 조사하고, 채팅으로 질의하며, agentic-work 배포에 연결하는 방법을 정리합니다.

참고 노트: [AWS Ops Agent 활용](https://vault.my-agentic-ai.click/s/p_jJ8bYhc1qaqD0OzKy2TCAK)

## 목차

- [AWS Ops Agent란](#aws-ops-agent란)
- [이름과 CLI](#이름과-cli)
- [핵심 기능](#핵심-기능)
- [적용 방법](#적용-방법)
- [agentic-work에 적용하기](#agentic-work에-적용하기)
- [설치·삭제 스크립트](#설치삭제-스크립트)
- [Chat으로 사용하기](#chat으로-사용하기)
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
- 이 repo의 installer 기본 리전은 **us-west-2**입니다(아래 [설치·삭제 스크립트](#설치삭제-스크립트)).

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
REGION=us-west-2   # 또는 ap-northeast-2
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
aws devops-agent create-agent-space --name "agentic-work" \
  --description "Operations check for agentic-work" --region $REGION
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

---

## 설치·삭제 스크립트

이 repo의 `installer.py` / `uninstaller.py`는 위 CLI 온보딩을 boto3로 옮긴 것입니다. 기본 대상은 agentic-work, 리전은 us-west-2입니다.

```bash
python3 installer.py --dry-run      # 리소스 탐색·계획만 출력 (생성 없음)
python3 installer.py                # IAM 역할 2개, Agent Space, 운영자 앱, skill
python3 installer.py --daily-check  # 추가: 하루 1회 자동 점검 (자동 실행·과금)
python3 uninstaller.py --dry-run    # 삭제 대상 확인
python3 uninstaller.py              # 확인 후 삭제 (--yes, --keep-roles 옵션)
```

설치 단계(모두 멱등):

1. Agent Space 역할 `DevOpsAgentRole-AgentSpace-agentic-work`
2. 운영자 앱 역할 `DevOpsAgentRole-WebappAdmin-agentic-work`
3. Agent Space 생성 (`standalone`)
4. 이 계정을 `monitor`로 연결·검증
5. 운영자 앱 활성화(IAM)
6. skill `agentic-work-operations` 등록 (ECS/AgentCore/Lambda/로그를 설치 시점에 기록)
7. (선택 `--daily-check`) 커스텀 에이전트 + 일 1회 트리거 — **기본 꺼짐**

삭제 순서: 트리거 → asset → 운영자 앱 비활성화 → Agent Space → IAM 역할 → 로컬 `config.json`.  
Agent Space를 지우면 **대화·조사 이력이 복구되지 않습니다.** UI 서버는 삭제 전에 종료하세요.

---

## Chat으로 사용하기

Chat을 쓰는 방법은 여러 가지입니다.

| 방법 | 개발 | 용도 |
|---|---|---|
| Ops Agent Web App Chat | 없음 | 운영자 기본 UI (Artifact 패널 포함) |
| Slack 양방향 | 없음 | 팀 채널에서 `@AWS DevOps Agent`로 요청 (비공개 채널) |
| 이 repo 로컬 Chat UI | 있음 | agentic-work와 같은 모양의 로컬 화면 |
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

---

## 보안 주의사항

- 연결 역할은 로그·리소스를 읽습니다. **로그에 사용자 대화·토큰이 있을 수 있습니다.**
- 에이전트 응답에 로그 내용이 인용될 수 있습니다. Slack/Teams 연동은 필요할 때만 켜세요.
- 고객 관리형 KMS는 Agent Space 생성 시 지정해야 합니다.
- 운영 환경에서는 IAM Identity Center(`--auth-flow idc`) 전환을 권장합니다.
- Access Token·OAuth secret은 Secrets Manager에 보관하세요.
- Continuum(소스 취약점 스캔)과는 목적이 다르며 비용도 별도입니다 → [../continuum](../continuum/README.md)


## 실행 결과

아래와 같이 AWS Inspector를 얻어진 이슈들을 조회하고 적절한 패치를 확인할 수 있습니다. 

<img width="1229" height="918" alt="image" src="https://github.com/user-attachments/assets/10034ad1-ecc9-424e-9fcd-c95fbb61a711" />


---

## 참고

- 제품: <https://aws.amazon.com/ops-agent/>
- 사용자 가이드: <https://docs.aws.amazon.com/devopsagent/latest/userguide/>
- Vault 정리: [AWS Ops Agent 활용](https://vault.my-agentic-ai.click/s/p_jJ8bYhc1qaqD0OzKy2TCAK)
- Continuum(취약점 스캔): [../continuum](../continuum/README.md)
