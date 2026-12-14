# AWS Ops Agent: agentic-work 운영 모니터링

AWS Ops Agent(구 AWS DevOps Agent)를 이 계정에 설치해서 agentic-work의 운영 상태를 채팅으로 확인하는 구성과, 그 과정의 조사·구현·검증 기록입니다.

- 작업 시점: 2026-12-14, 대상 계정/리전: `us-west-2`
- **현재 상태: 설치 완료, 채팅 UI 실행 가능.** Agent Space `agentic-work`(`e75ca6bc-8550-40ae-bd9d-84944121ccce`), IAM 역할 2개, 운영자 앱, skill 1개가 있고 일일 자동 점검은 만들지 않았습니다. 질문마다 에이전트 실행 시간으로 과금됩니다.
- 이 repo의 파일

| 파일 | 역할 |
|---|---|
| `installer.py` | IAM 역할, Agent Space, 계정 연결, 운영자 앱, skill을 만드는 boto3 스크립트 |
| `uninstaller.py` | 위 리소스를 순서대로 삭제 |
| `application/` | 로컬 채팅 UI (FastAPI 서버 + React/Vite 프런트엔드) |
| `config.json` | installer가 기록하는 리소스 ID (git 제외) |

> 신뢰 수준 표기
> - **[확인]** 이 계정에서 CLI로 직접 확인한 내용입니다.
> - **[검색 요약]** 공식 문서 페이지 본문을 읽지 못해서, 웹 검색으로 보충한 내용입니다. AWS 페이지 인용과 서드파티 블로그가 섞여 있습니다. 가격, 리전, 개명일처럼 중요한 값은 **설정 전에 AWS 공식 페이지에서 다시 확인**하세요.

## 목차

1. [이름이 바뀐 서비스](#1-이름이-바뀐-서비스)
2. [무엇을 하는 서비스인가](#2-무엇을-하는-서비스인가)
3. [이 계정의 현재 상태](#3-이-계정의-현재-상태)
4. [agentic-work에 적용하기](#4-agentic-work에-적용하기)
5. [설정 순서](#5-설정-순서)
6. [비용](#6-비용)
7. [리전](#7-리전)
8. [보안과 개인정보 주의사항](#8-보안과-개인정보-주의사항)
9. [정리(삭제)](#9-정리삭제)
10. [구현과 검토 이력](#10-구현과-검토-이력)
11. [미확인 사항](#11-미확인-사항)

---

## 1. 이름이 바뀐 서비스

| | 이름 |
|---|---|
| 현재 | **AWS Ops Agent** |
| 이전 | AWS DevOps Agent |

- **[검색 요약]** AWS 페이지의 문구: "AWS Ops Agent (formerly DevOps Agent) … is the next evolution of AWS DevOps Agent, expanding beyond incident response to deliver proactive, intelligent operations."
- **[검색 요약]** 개명일은 2026-12-02라는 보도가 있으나, 출처는 서드파티 블로그(Qovery)입니다. AWS 공식 날짜는 확인하지 못했습니다.
- **[확인] CLI와 API 이름은 아직 옛 이름입니다.** 이름 때문에 헤매기 쉬운 부분입니다.

```bash
aws devops-agent help     # 이 이름으로만 존재 (aws ops-agent 는 없음)
```

- 문서 URL도 `docs.aws.amazon.com/devopsagent/...` 그대로입니다. **[검색 요약]**
- AWS CLI는 2.43.7에서 확인했습니다. 구버전(2.37.9)에서 `continuum` 명령이 없었던 사례가 있어서, `devops-agent`가 보이지 않으면 먼저 CLI를 업그레이드하세요.
- 같은 CLI에 `devops-guru`(Amazon DevOps Guru)도 있습니다. 이름이 비슷하지만 **별개의 서비스**입니다.

## 2. 무엇을 하는 서비스인가

**[검색 요약]** 장애 대응에서 시작해 운영 전반으로 범위를 넓힌 에이전트입니다.

- 장애를 조사하고 완화 방안을 제안합니다.
- 배포 전 코드 변경의 위험을 분석합니다.
- 애플리케이션 신뢰성을 지속적으로 개선하도록 권고합니다. AWS, 멀티클라우드, 온프레미스 환경을 다룬다고 합니다.
- 결과를 Slack, Microsoft Teams, ServiceNow, PagerDuty로 전달할 수 있습니다.
- 권고 사항은 코딩 에이전트나 동료에게 넘길 수 있는 "agent-ready spec" 형태로 나옵니다.
- 운영 상태 대시보드를 제공합니다.
- 도메인 애드온 두 가지가 preview입니다: Networking, FinOps.

### CLI로 확인한 기능 범위 **[확인]**

`aws devops-agent help`에 보이는 명령을 묶으면 다음과 같습니다.

| 영역 | 명령 |
|---|---|
| Agent Space | `create/get/update/delete-agent-space`, `list-agent-spaces` |
| 리소스 연결 | `associate-service`, `disassociate-service`, `register-service`, `list-services`, `list-associations`, `validate-aws-associations` |
| 대화와 작업 | `create-chat`, `get-chat`, `list-chats`, `create-backlog-task`, `list-backlog-tasks`, `list-executions` |
| 결과 | `list-recommendations`, `get-recommendation`, `update-recommendation`, `list-journal-records` |
| 자동 실행 | `create-trigger`, `list-triggers`, `update-trigger`, `delete-trigger`, `list-webhooks` |
| 기타 | `list-goals`, `create-asset`, `create-private-connection`, `enable-operator-app`, `get-account-usage` |

- `get-account-usage`로 사용량을 조회할 수 있어 보입니다. 비용 관리에 쓸 수 있는지는 시험하지 않았습니다.
- `create-private-connection`은 VPC 안의 자원에 접근하는 용도로 보입니다. 확인하지 못했습니다.

## 3. 이 계정의 현재 상태

**[확인]** 2026-12-14 설치 후 조회 결과입니다.

| 항목 | 상태 |
|---|---|
| Agent Space (us-west-2) | `agentic-work` (`e75ca6bc-8550-40ae-bd9d-84944121ccce`), 모드 `standalone` |
| AWS 계정 연결 | 1건, 상태 `valid` (이 계정을 `monitor`로 연결) |
| 운영자 앱 | 활성(IAM 인증). URL은 `https://<agentSpaceId>.aidevops.global.app.aws` 형식 |
| skill | `agentic-work-operations`(직접 등록). 서비스가 기본으로 넣은 `sample-skip-scheduled-maintenance`도 보임 |
| 트리거 / 커스텀 에이전트 | 없음 (일일 점검을 켜지 않음) |
| 대화 | 1건 (`ECS 서비스 정상 여부 확인 요청`, 설치 후 시험 질문) |
| IAM 역할 | `DevOpsAgentRole-AgentSpace-agentic-work`, `DevOpsAgentRole-WebappAdmin-agentic-work` |
| agentic-work 전용 CloudWatch 알람 | 없음. 계정 전체에 `DiskSpaceUtilizationAlarm` 하나뿐이고 `INSUFFICIENT_DATA` |
| 월 사용량 (`get-account-usage`) | 조사, 평가, 온디맨드 등 모든 항목이 0.0시간, 한도 -1. 기간 2026-12-01부터 |

- us-east-1에는 Agent Space가 없습니다(설치 전 조회).
- 위 사용량이 0.0인 이유는 확인하지 못했습니다. 시험 질문 1건이 이미 있었는데도 0입니다. 집계 지연이거나, 채팅이 이 지표에 포함되지 않을 수 있습니다. 비용 확인용 근거로 쓰지 마세요.

## 4. agentic-work에 적용하기

운영 상태를 확인하고 싶을 때 연결할 대상입니다. **[확인]**

| 종류 | 이름 | 상태 |
|---|---|---|
| ECS 서비스 | `service-for-agentic-work` | ACTIVE, 실행 1 / 목표 1 |
| AgentCore Runtime | `agentic_work` | READY |
| 로그 그룹 | `/ecs/app-for-agentic-work` | 보존 기간 미설정 |
| 로그 그룹 | `/aws/bedrock-agentcore/runtimes/agentic_work-*-DEFAULT` (2개) | 보존 기간 미설정 |
| 로그 그룹 | `/aws/lambda/lambda-schedule-for-agentic-work` | 보존 기간 미설정 |
| 로그 그룹 | `/aws/bedrock-agentcore/evaluations/results/agentic_work_langgraph_online_eval-*` (2개) | 보존 기간 미설정 |

같은 계정에 `service-for-ob-note`, `litellm-service`, `service-for-ai-portal` 등 다른 서비스도 돌고 있습니다. 연결 범위를 agentic-work로 좁히려면 역할 권한에서 리소스를 한정해야 합니다.

**현실적인 사용 방식**
- agentic-work에는 전용 알람이 없어서, 알람 이벤트로 조사를 시작하는 트리거 방식은 지금 쓸 수 없습니다.
- 채팅으로 직접 질문하는 방식(`create-chat`)부터 시작하는 것이 현실적입니다. 예: "service-for-agentic-work의 최근 1시간 오류 로그를 요약해 줘."
- 알람을 만들면 트리거 기반 조사로 확장할 수 있습니다.

## 5. 설정 순서

**[검색 요약]** 공식 CLI 가이드 기준입니다. 정확한 파라미터와 신뢰 정책은 도움말(`aws devops-agent <command> help`)과 공식 문서로 확인한 뒤 실행하세요. 아래는 흐름 설명이고, 그대로 실행해도 되는 검증된 스크립트가 아닙니다.

1. **IAM 역할 생성** **[확인: 공식 CLI 온보딩 가이드]**
   - Agent Space 역할: 신뢰 주체 `aidevops.amazonaws.com`, 조건 `aws:SourceAccount`와 `aws:SourceArn = arn:aws:aidevops:<REGION>:<ACCOUNT>:agentspace/*`. AWS 관리형 정책 `AIDevOpsAgentAccessPolicy`를 붙이고, Resource Explorer 서비스 연결 역할 생성용 인라인 정책을 추가합니다.
   - 운영자 앱 역할: 같은 신뢰 주체에 `sts:TagSession`을 추가하고 `AIDevOpsOperatorAppAccessPolicy`를 붙입니다.
   - `AIDevOpsAgentAccessPolicy`는 약 1,000개 액션을 가진 읽기 위주 관리형 정책이며 `logs:GetLogEvents`, `logs:StartQuery`를 포함합니다. 계정 전체가 대상이고 agentic-work로 좁힐 수 없습니다.
2. **Agent Space 생성**: 에이전트 설정의 범위를 정하는 논리적 컨테이너입니다. 데이터는 만든 리전에 저장됩니다.

   ```bash
   aws devops-agent create-agent-space --name "agentic-work" \
     --description "Operations check for agentic-work" --region us-west-2
   # 응답의 agentSpace.agentSpaceId 를 저장
   ```

   선택 옵션: 고객 관리형 KMS 키(`--kms-key-arn`), 태그, 로케일.
3. **AWS 리소스 연결**: `associate-service`로 이 계정을 연결하고 `validate-aws-associations`로 검증합니다.
4. **(선택) 연동**: Slack, ServiceNow 등. AWS Organizations 모드도 있으나 GovCloud와 중국 리전은 지원하지 않는다고 합니다. **[검색 요약]**
5. **질문하기**: `create-chat`으로 질문, 또는 `create-backlog-task`로 조사를 맡깁니다.
6. **결과 확인**: `list-recommendations`, `get-recommendation`.
7. Terraform 경로도 있다고 합니다(`agent_space_name`을 `terraform.tfvars`에 설정하고 배포한 뒤 `./post-deploy.sh`). **[검색 요약]** 직접 확인하지 않았습니다.

### 설치 스크립트 (`installer.py`, `uninstaller.py`)

```bash
python3 installer.py --dry-run      # agentic-work 리소스를 찾아 계획만 출력 (아무것도 만들지 않음)
python3 installer.py                # IAM 역할 2개, Agent Space, 운영자 앱, skill 생성 (확인 프롬프트)
python3 installer.py --daily-check  # 추가: 하루 1회 자동 점검 에이전트 (자동으로 돌며 과금됨)
python3 uninstaller.py --dry-run    # 삭제 대상 확인
python3 uninstaller.py              # 트리거, asset, 운영자 앱, Agent Space, IAM 역할 삭제
```

- `--dry-run`은 읽기 전용이고 이 계정에서 실행해 보았습니다(ECS 1, AgentCore 1, Lambda 1, 로그 그룹 6 발견).
- 실제 설치를 2026-12-14에 실행했고 성공했습니다(아래 "검증 상태" 참고).

### 채팅 UI (`application/`)

Agent Space에 질문하는 로컬 채팅 화면입니다. agent-skills의 `application/web`과 같은 React + Vite 구성과 디자인 토큰(`agent.css`)을 따랐고, 백엔드는 FastAPI입니다.

```bash
./run_local.sh      # 프런트엔드 빌드 → 8501 포트 점유 프로세스 종료 → 서버 실행
```

`http://localhost:8501/`을 브라우저에서 엽니다. 수동으로 하려면 아래와 같이 합니다.

```bash
cd application
pip install -r requirements.txt
(cd web && npm install && npm run build)
python3 run.py
```

- 개발 모드: `python3 run.py` 실행 상태에서 `cd web && npm run dev` (포트 5173이 `/api`를 8501로 프록시). 접속 토큰은 없습니다.
- Agent Space ID는 `config.json`(installer가 기록) 또는 환경 변수 `OPS_AGENT_SPACE_ID`에서 읽습니다. 없으면 화면에 안내가 나옵니다.
- 흐름: `create-chat` → `send-message`(이벤트 스트림을 SSE로 중계) → 토큰 단위 출력. 대화 목록, 이전 대화 불러오기, 라이트/다크 테마를 지원합니다.
- **로컬 전용 보안 모델**: `127.0.0.1` 바인딩만 허용(`--allow-remote` 없이는 거부), Host 헤더 검증, 상태 변경 요청의 same-origin 및 `X-Requested-With` 검증, CSP, 모델 출력은 HTML을 렌더링하지 않는 Markdown으로만 표시. 이 UI 뒤의 에이전트가 계정 전체 로그를 읽을 수 있고 질문마다 과금되기 때문입니다.

**검증 상태 (2026-12-14, 실제 설치 후)**
- 설치(`installer.py`)는 첫 실행에 성공했습니다: IAM 역할 2개, Agent Space, AWS 계정 연결(`valid`), 운영자 앱, skill.
- 실제 질문 1건을 UI 서버로 보내 스트림을 확인했습니다("service-for-agentic-work ECS가 정상인지 한 문장으로"). 에이전트는 skill을 읽고 `describe_services`를 호출해서 "ACTIVE, 원하는 태스크 1개 중 1개 실행 중"이라고 답했습니다. 토큰은 입력 8 / 출력 701이었습니다.
- TypeScript 타입 검사와 프로덕션 빌드, 서버 접근 가드(Host, Origin, CSRF 헤더, 경로 이탈)를 확인했습니다(접속 토큰은 이후 제거).
- **브라우저에서 화면을 직접 띄워 보지는 못했습니다.** 레이아웃과 스타일은 확인하지 않았습니다.
- 승인(approval) 버튼은 승인 요청이 실제로 발생하는 질문을 해 보지 않아서 동작을 확인하지 못했습니다.

**실제 이벤트 스트림에서 알게 된 것** (API 모델만으로는 알 수 없던 내용)

`contentBlockStart`의 `type`으로 블록 종류가 구분됩니다. `text`를 그대로 이어 붙이면 답이 아닌 내용이 섞입니다.

| type | 의미 | UI 처리 |
|---|---|---|
| `thinking`, `thinking_duration` | 모델 사고 과정(영어 원문) | 접힌 "사고 과정"으로만 표시 |
| `text` | 단계 사이의 짧은 진행 멘트 | 작업 중에만 표시, 최종 답변으로 대체 |
| `load_skill`, `tool_summary` | 도구 실행. `"<제목>{tool_call json}{tool_result json}"` 형태 | 제목만 "단계"로 표시 (JSON은 숨김) |
| `context_usage` | 컨텍스트 사용률 JSON | 숨김 |
| `final_response` | 최종 답변 | 본문으로 표시 |
| `chat_title` | 제안 제목 | 숨김 |

- 알 수 없는 type은 무시합니다. 새 블록 종류가 생겨도 원시 JSON이 화면에 나오지 않게 하기 위해서입니다.
- 도구 호출 JSON에는 계정 리소스 이름과 응답 내용이 들어 있으므로 화면에 그대로 내지 않습니다.
- 대화 이력(`list-journal-records`)의 `content`는 JSON 문자열(`{"role","content":[...]}`)입니다. 도구 호출/결과도 레코드라서 텍스트 부분만 골라 사용자 질문과 최종 답변으로 복원합니다. 실제 기록으로 시험해서 질문 1개 + 답변 1개가 나오는 것을 확인했습니다.
- 대화는 첫 메시지를 보낸 뒤에야 `list-chats`에 나타납니다(만들기만 한 빈 대화는 목록에 없음).

**API 제약** (UI 서버에서 부딪혀 고친 것)
- `userId`는 `[a-zA-Z0-9_.-]+`만 허용합니다. IAM ARN은 쓸 수 없어 사용자 이름만 사용합니다.
- `list-chats`의 `maxResults`는 1~20입니다.

## 6. 비용

**[검색 요약, 서드파티 블로그 포함]** 설정 전에 AWS 공식 가격 페이지에서 반드시 다시 확인하세요.

종량제이며 **에이전트가 일하는 시간(초) 기준**이고 유휴 시간은 무료입니다.

| 작업 | 가격 |
|---|---|
| 조사, 평가, 온디맨드 SRE 작업(채팅, 커스텀 에이전트) | $0.0083 / agent-second (약 $29.88 / 시간) |
| 코드 변경 위험 분석 | 2027-02-02까지 무료, 이후 $0.0036 / agent-second |
| 코드 변경 위험 분석 + 검증 테스트 | 2027-02-02까지 무료, 이후 $0.0042 / agent-second |

- 체험: 2개월. 월별로 Agent Space 10개, 조사 20시간, 평가 15시간, 채팅 20시간이 포함된다고 합니다.
- 예시(출처 기재 수치): 8분짜리 조사 10건이면 월 $39.84, 조사 80건 + 채팅 100건이면 월 $343.62.
- AWS Support 고객은 월별 크레딧이 있습니다.
- **연결된 서비스의 비용은 별도입니다.** 예: CloudWatch Logs Insights 쿼리. agentic-work의 로그 그룹은 보존 기간이 없어 로그가 계속 쌓여 있으므로, 에이전트가 넓은 범위를 조회하면 쿼리 비용이 커질 수 있습니다.

## 7. 리전

**[검색 요약]** 출처마다 지원 리전 수가 다릅니다. us-west-2(Oregon)는 두 출처 모두에 포함되어 있습니다.

| 출처 | 지원 리전 |
|---|---|
| 서드파티 블로그 (Logeshwaran.org) | 16개 리전 |
| AWS CLI 온보딩 가이드 | 6개 리전: N. Virginia, Oregon, Sydney, Tokyo, Frankfurt, Ireland. 다만 오래된 목록일 가능성이 있다고 판단 |
| 애드온 (Qovery) | Networking 10개 리전, FinOps는 N. Virginia만 |

현재 리전 목록은 AWS의 "Supported Regions" 페이지를 확인하세요.

## 8. 보안과 개인정보 주의사항

- 연결 역할은 로그와 리소스를 읽게 됩니다. **로그에 사용자 대화나 토큰이 들어 있을 수 있습니다.** 연결 전에 `/ecs/app-for-agentic-work` 등에 어떤 내용이 남는지 확인하세요.
- 권한은 agentic-work 리소스(서비스, 로그 그룹)로 한정하고, 읽기 전용으로 시작하세요. 다른 서비스(ob-note, ai-portal 등)가 같은 계정에 있습니다.
- 에이전트 응답에는 로그 내용이 인용될 수 있습니다. Slack이나 Teams로 보내는 연동은 필요할 때만 켜세요.
- 고객 관리형 KMS 키를 쓰려면 Agent Space를 만들 때 지정해야 합니다.
- 이 서비스는 Continuum(소스 코드 취약점 스캔)과 목적이 다릅니다. 같은 계정에서 따로 비용이 발생합니다.

## 9. 정리(삭제)

```bash
python3.13 uninstaller.py --dry-run   # 삭제 대상만 출력 (읽기 전용)
python3.13 uninstaller.py             # 확인 프롬프트 후 삭제 (--yes 로 생략, --keep-roles 로 역할 유지)
```

삭제 순서: 트리거 → asset(skill, 커스텀 에이전트) → 운영자 앱 비활성화 → Agent Space → IAM 역할 → 로컬 `config.json`. Agent Space가 삭제되지 않으면 역할은 지우지 않고 중단합니다.

- `--dry-run`은 이 계정에서 실행해 확인했습니다: Agent Space 1, 트리거 0, asset 2, IAM 역할 2.
- 삭제하면 Agent Space의 **대화와 조사 이력이 모두 사라지고 복구되지 않습니다.**
- 실제 삭제 동작은 **실행해 보지 않았습니다.** `delete-agent-space`가 연결(association)이나 운영자 앱이 남아 있을 때 어떻게 반응하는지는 확인하지 못했습니다.
- UI 서버는 별도 프로세스입니다. 삭제 전에 종료하세요(`kill $(cat /tmp/ops-ui-run.pid)` 또는 실행한 터미널에서 중지).

## 10. 구현과 검토 이력

작업 순서대로 무엇을 만들고 무엇을 확인했는지 정리합니다. 확인하지 못한 것은 그렇게 적었습니다.

### 10-1. 서비스 식별

- 처음에는 "AWS Ops Agent"를 정확히 아는 서비스가 아니어서 CLI를 조회했고, `aws devops-agent`와 `aws aiops`, `aws devops-guru`가 보였습니다. **이름만 보고 "다른 서비스"라고 판단한 것은 오류였습니다.** AWS 문서를 확인하니 Ops Agent가 DevOps Agent의 새 이름이었습니다([1장](#1-이름이-바뀐-서비스)).
- 이름이 바뀐 시점이라 CLI/API 이름만 옛 이름으로 남아 있습니다.

### 10-2. 설치 스크립트

`installer.py`는 공식 CLI 온보딩 가이드의 절차를 boto3로 옮긴 것입니다.

| 단계 | 내용 | 비고 |
|---|---|---|
| 1 | Agent Space 역할 `DevOpsAgentRole-AgentSpace-agentic-work` | 신뢰 주체 `aidevops.amazonaws.com` + `SourceAccount`/`SourceArn` 조건, `AIDevOpsAgentAccessPolicy` + Resource Explorer 서비스 연결 역할 인라인 정책 |
| 2 | 운영자 앱 역할 `DevOpsAgentRole-WebappAdmin-agentic-work` | `sts:TagSession` 추가, `AIDevOpsOperatorAppAccessPolicy` |
| 3 | Agent Space 생성 | `awsSourceMode=standalone` |
| 4 | 이 계정을 `monitor`로 연결, `validate-aws-associations` | 역할 전파 지연에 대비해 최대 6회 재시도 |
| 5 | 운영자 앱 활성화(IAM 인증) | `--no-operator-app`으로 생략 가능 |
| 6 | skill `agentic-work-operations` 등록 | 설치 시점에 ECS/AgentCore/Lambda/로그 그룹을 찾아 본문에 기록 |
| 7 | (선택 `--daily-check`) 커스텀 에이전트 + 일 1회 트리거 | **기본은 꺼짐.** 켜면 자동으로 돌며 과금 |

- 모든 단계가 멱등입니다(있으면 재사용). 실행 전 계획을 출력하고 확인을 받습니다(`--yes`로 생략).
- `--dry-run`은 AWS에 아무것도 만들지 않고 찾은 리소스와 skill 본문을 출력합니다.
- **버그를 하나 고쳤습니다.** `--dry-run`에서 AgentCore 런타임이 "없음"으로 나왔습니다. `list_agent_runtimes`가 10개씩 페이지로 반환하는데 첫 페이지만 읽은 것이 원인이었고, 페이지네이션을 추가했습니다(런타임이 10개를 넘으면 뒤쪽 항목이 빠집니다).
- **실제 설치는 첫 실행에 성공했습니다**(역할 2, Agent Space, 연결 `valid`, 운영자 앱, skill).

### 10-3. 채팅 UI

**왜 새로 만들었나.** 채팅 API(`create-chat` → `send-message`)는 응답이 이벤트 스트림입니다. 콘솔의 운영자 앱이 이미 화면을 제공하지만, agentic-work와 같은 모양으로 쓰기 위해 로컬 UI를 만들었습니다.

**구성 결정과 이유**
- `agent-skills/application`을 수정하지 않고 **독립 앱**으로 만들었습니다. 구조와 CSS만 참조했습니다. 이 화면은 계정 전체를 읽는 에이전트로 이어지므로 로컬 전용으로 두는 편이 안전하다고 판단했습니다.
- 처음에는 정적 HTML + JS 한 파일로 만들었는데, agent-skills와 구성이 많이 달랐습니다. 이후 **React 19 + Vite 6 + TypeScript**로 다시 만들고, `agent.css`의 색 토큰(다크/라이트), 사이드바, 메시지 행, 둥근 입력창, 모바일 사이드바를 같은 클래스명으로 가져왔습니다(`agent.css`, 780줄).
- 백엔드는 FastAPI(`server.py`, `run.py`)입니다.

**프런트엔드 (`application/web/src`)**

| 파일 | 역할 |
|---|---|
| `App.tsx` | 상태, 대화 생성/선택 |
| `api.ts` | REST 호출, `send-message` 스트림을 POST + `fetch` 본문 읽기로 수신(EventSource는 POST 불가) |
| `hooks/useChatStream.ts` | 스트림 이벤트 해석, 이력 복원 |
| `components/` | `Sidebar`, `ChatThread`, `MessageBubble`, `ChatInput` |
| `styles/agent.css`, `theme.ts` | 디자인 토큰, 테마(다크 기본) |

기능: 새 대화, 대화 목록, 이전 대화 불러오기, 토큰 단위 스트리밍, 중지, 추천 질문 4개, 승인/거절 버튼, 라이트/다크, 한글 입력(IME) 중 Enter 오전송 방지.

**서버 (`application/server.py`)**

| 경로 | 동작 |
|---|---|
| `GET /api/status` | Agent Space 설정 여부 |
| `GET/POST /api/chats` | 대화 목록(20개), 새 대화 |
| `GET /api/chats/{id}/history` | 대화 이력(journal records) |
| `POST /api/chats/{id}/send` | `send-message` 스트림을 SSE로 중계 |
| `GET /`, `/assets/*` | 빌드된 프런트엔드 (`web/dist`) |

**로컬 전용 보안 모델.** 에이전트가 계정 전체 로그를 읽고 질문마다 과금되므로 한 명의 로컬 사용자만 쓰는 것으로 설계했습니다.
- `127.0.0.1` 바인딩만 허용합니다(`--allow-remote` 없이는 거부).
- 접속 토큰은 없습니다. agent-skills처럼 주소만 열면 됩니다. 대신 위의 loopback 바인딩, Host/Origin 검사가 방어선입니다. 같은 PC에서 실행되는 다른 프로그램은 이 포트에 접근할 수 있습니다.
- Host 헤더를 검증하고(DNS rebinding 차단), 상태 변경 요청은 same-origin과 `X-Requested-With`를 요구합니다(CSRF 차단).
- CSP로 인라인 스크립트를 막고, 모델 출력은 Markdown으로만 렌더링합니다(raw HTML 불가, 링크는 `noopener noreferrer`).
- 정적 파일 서빙은 `web/dist` 밖으로 나가는 경로를 거부합니다.

### 10-4. 검증한 것

| 항목 | 결과 |
|---|---|
| TypeScript 타입 검사 + 프로덕션 빌드 | 통과 |
| 서버 접근 가드 (실제로 서버를 띄워 확인) | 잘못된 Host 403, Origin 없음/외부 Origin/CSRF 헤더 없음 403, 경로 이탈 404, `0.0.0.0` 바인딩 거부 |
| 설치 후 `get-agent-space`, `list-associations`, `get-operator-app`, `list-assets`, `list-triggers` | 모두 기대한 값 |
| 실제 질문 1건 (`service-for-agentic-work`가 정상인지 한 문장으로) | 에이전트가 skill을 읽고 `describe_services`를 호출해 "ACTIVE, 원하는 태스크 1개 중 1개 실행 중, 최근 배포 실패 없음"이라고 답함  |
| 대화 이력 복원 | 실제 journal 기록에서 질문 1개 + 최종 답변 1개로 복원됨 |
| `uninstaller.py --dry-run` | 설치된 리소스를 정확히 찾음 (삭제 자체는 실행하지 않음) |

### 10-5. 실제 실행에서 발견해 고친 문제

API 모델만 보고 작성한 코드가 실제 호출에서 어긋난 곳입니다. 설치 전에는 알 수 없던 내용입니다.

1. **경로 순서.** 모든 경로를 받는 정적 파일 라우트를 `/api` 라우트보다 먼저 등록해서 API가 404를 반환했습니다. 파일 맨 끝으로 옮겼습니다.
2. **`userId` 형식.** `[a-zA-Z0-9_.-]+`만 허용합니다. IAM ARN(`arn:aws:iam::…:user/…`)을 쓰던 것을 사용자 이름만 쓰도록 바꿨습니다.
3. **`list-chats`의 `maxResults`.** 최대 20입니다. 50을 쓰던 것을 20으로 바꿨습니다.
4. **`re` 임포트 누락.** 위 2번을 고치다가 생긴 실수로 서버가 500을 냈습니다. 임포트를 추가했습니다.
5. **스트림 블록 혼합.** 이벤트 스트림에는 사고 과정, 도구 호출 JSON, 사용률이 섞여 있습니다. 텍스트를 그대로 이어 붙이면 답변에 JSON이 나옵니다. 블록 종류별 처리 표를 아래에 둡니다.
6. **대화 이력 형식.** 이력 레코드의 `content`는 JSON 문자열이고 도구 호출/결과도 레코드입니다. 처음에는 단순 문자열로 가정해서 복원이 맞지 않았고, 실제 기록으로 구조를 확인한 뒤 고쳤습니다.
7. **서버 기동 실패.** `python3`가 `uvicorn`이 없는 인터프리터(`/opt/homebrew/bin/python3`)를 가리켜서 `ModuleNotFoundError`로 즉시 종료했습니다. 패키지가 있는 `python3.13`으로 실행합니다.

**이벤트 스트림의 블록 종류** (`contentBlockStart`의 `type`, 실제 질문 1건에서 관찰)

| type | 의미 | UI 처리 |
|---|---|---|
| `thinking`, `thinking_duration` | 모델 사고 과정(영어) | 접힌 "에이전트의 사고 과정"으로만 표시 |
| `text` | 단계 사이의 짧은 진행 멘트 | 작업 중에만 표시, 최종 답변으로 대체 |
| `load_skill`, `tool_summary` | 도구 실행. `"<제목>{tool_call json}{tool_result json}"` | 제목만 "단계"로 표시, JSON은 숨김 |
| `context_usage` | 컨텍스트 사용률 JSON | 숨김 |
| `final_response` | 최종 답변 | 본문 |
| `chat_title` | 제안 제목 | 숨김 |

- 알 수 없는 type은 무시합니다. 새 블록 종류가 생겨도 원시 JSON이 화면에 나오지 않게 하기 위해서입니다.
- 도구 호출 JSON에는 계정 리소스 이름과 응답 내용이 들어 있어서 화면에 그대로 내지 않습니다.
- 대화는 첫 메시지를 보낸 뒤에야 `list-chats`에 나타납니다(빈 대화는 목록에 없음).

### 10-6. 사용 방법

가장 간단한 방법은 `./run_local.sh`입니다(agent-skills의 `run_local.sh`와 같은 방식). `npm install` + `npm run build`를 하고, 포트(기본 8501, `PORT=9000 ./run_local.sh`로 변경)를 쓰는 기존 프로세스를 종료한 뒤 서버를 실행합니다. `fastapi`/`uvicorn`/`boto3`가 있는 Python을 찾아 쓰고, 없으면 `requirements.txt`를 설치합니다. agent-skills와 달리 `127.0.0.1`에만 바인딩합니다. 수동 실행은 다음과 같습니다.

```bash
# 한 번만: 프런트엔드 빌드와 파이썬 패키지
cd application
python3.13 -m pip install -r requirements.txt
(cd web && npm install && npm run build)

# 실행: http://localhost:8501/ 을 브라우저에서 엽니다
python3.13 run.py
```

- `python3`가 환경에 따라 다른 인터프리터일 수 있습니다. `uvicorn`, `fastapi`, `boto3`가 있는 Python을 쓰세요.
- 개발 모드: `run.py`를 켜 둔 상태에서 `cd web && npm run dev` (포트 5173이 `/api`를 8501로 프록시). 접속 토큰은 없습니다.
- Agent Space는 `config.json`(installer 기록) 또는 환경 변수 `OPS_AGENT_SPACE_ID`에서 읽고.
- 종료: 실행한 터미널에서 중지하거나 해당 프로세스를 `kill` 하세요.

### 10-7. 검증하지 못한 것

- **브라우저에서 화면을 직접 띄워 보지 않았습니다.** 레이아웃, 스타일, 라이트/다크 모습, 모바일 사이드바는 확인하지 않았습니다. 빌드와 API 수준까지만 확인했습니다.
- **승인(approval) 버튼.** 승인 요청이 실제로 발생하는 질문을 해 보지 않아서 필드 이름과 동작이 맞는지 모릅니다.
- **긴 조사.** 시험은 한 문장 답변이 나오는 짧은 질문 1건뿐입니다. 로그 분석처럼 오래 걸리는 질문에서 스트림이 끊기는지, 응답 시간과 비용이 얼마인지는 모릅니다.
- **`--daily-check`**(커스텀 에이전트와 일일 트리거)는 실행하지 않았습니다.
- **`uninstaller.py`의 실제 삭제**는 실행하지 않았습니다.
- **UI 서버의 동시 접속과 장시간 가동.** 한 사용자의 짧은 사용만 확인했습니다.

## 11. 미확인 사항

설치와 시험 질문으로 해소된 항목은 뺐습니다(IAM 신뢰 정책, 정책 이름, `associate-service`의 `aws`/`monitor` 형식, ECS 조회 동작).

**서비스와 문서**
- 공식 문서 본문을 직접 읽지 못한 부분이 있습니다(개명일, 가격, 지원 리전은 [검색 요약]).
- 이 계정의 체험(trial) 자격 여부, 실제 청구 금액. `get-account-usage`는 시험 질문 뒤에도 0.0이었습니다.

**범위와 동작**
- 에이전트의 접근 범위를 agentic-work로 좁힐 수 있는지. 관리형 정책이라 현재는 계정 전체입니다.
- AgentCore Runtime 로그와 ECS 로그를 에이전트가 실제로 조회하는지(시험 질문은 ECS `describe_services`만 사용).
- `create-private-connection`의 용도(VPC 내부 자원 접근으로 추정).
- Networking, FinOps 애드온(preview).
- 알람을 만들어 트리거 기반 조사로 확장했을 때의 동작.

**이 repo의 구현**
- [10-7](#10-7-검증하지-못한-것)의 항목들.

## 참고

- 제품 페이지: <https://aws.amazon.com/ops-agent/>
- 사용자 가이드(URL은 옛 이름 유지): <https://docs.aws.amazon.com/devopsagent/latest/userguide/>
- 관련 조사: [../continuum](../continuum/README.md) — 소스 코드 취약점 스캔 서비스
