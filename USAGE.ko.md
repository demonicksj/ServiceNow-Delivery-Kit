# 사용법

딜리버리 팀원이 실제 프로젝트에서 이 번들을 쓰는 순서입니다. 빈 폴더에서 시작해 승인된 산출물까지 갑니다. 먼저 `INSTALL.md`대로 설치하세요. 영어판은 `USAGE.md`입니다.

## 설치 후 위치

| 항목 | 위치 |
|---|---|
| Skill | `~/.claude/skills/sn-project-init`, `sn-deliverable`, `sn-workshop-prep`, `sn-next-steps` |
| 페르소나 Agent | `~/.claude/agents/sn-*.md` |
| 번들(CLI, 지식, 골격) | `~/.sn-delivery/bundle/` |
| 프로젝트 등록부 | `~/.sn-delivery/registry.json` |
| Skill 원본(이 저장소) | `skills/`, `agents/`, `sndelivery/` |

Skill을 고칠 때는 이 저장소에서 고친 뒤 설치기를 다시 실행하세요. 설치된 사본은 직접 고치지 않습니다.

## 1. 프로젝트 위키 만들기

1. `harness/evals/customers/northwind-bank.json`을 복사해 프로젝트 내용으로 채웁니다. 항목은 `customer`, `project`, `products`, `phases`, `workstreams_in`, `workstreams_out`, `delivery_model`, `sow_path`(SOW가 있을 때), `instance`, `release`, `start_date`, `phase_dates`, `team`(이름, `delivery` 또는 `customer` 구분, Now Create 역할), `language`입니다.
2. Claude Code에서 프로젝트 위키를 둘 폴더를 열고 이렇게 요청합니다.
   "Set up the project wiki for this customer using `<답변 파일>`." (한국어로 요청해도 됩니다.)
3. `sn-project-init` skill이 `init`을 실행해 다음을 만듭니다.
   - `00-Project/`: Overview, Scope, Team-and-Roles, Timeline, Decision-Log, Status
   - `10-Plan/<phase>/<task>.md`: Now Create Task마다 노트 1개. 담당자와 승인자는 팀 정보에서 채웁니다.
   - `20-Deliverables/`, `30-Workshops/`, `90-Reference/`
4. Task는 `candidate`로 시작합니다. `sow_path`가 있으면 선택한 Phase와 Workstream의 Task는 `in scope`로 시작합니다.

답이 없는 항목은 `[TBD: PM <항목>]`으로 남습니다. 추측하지 말고 나중에 위키에서 채우세요.

## 2. 워크샵 준비

예: "Prepare the incident workshop."

`sn-workshop-prep`이 `30-Workshops/`에 브리프를 씁니다. 팀에서 이름을 가져온 참석자, 사전 자료, 진행 순서, 꼭 물어볼 질문 목록이 들어갑니다. 질문 목록은 최대 10개이고 `must`가 먼저 오며, 질문마다 왜 중요한지와 되물을 질문(probe)이 붙습니다. 지난 회의에서 남은 질문도 이어서 들어갑니다. 검증기가 빈칸, 자격 증명, 다른 고객사 이름을 검사합니다.

## 2b. 회의 기록

회의가 끝나면 전문(transcript)이나 메모를 넘깁니다.
예: "Process the meeting notes in `<폴더>` for this wiki."

`sn-meeting-notes`는 전문을 끝까지 읽습니다. 회의가 많으면 회의마다 서브에이전트 하나씩 붙여 읽습니다. 그다음 이렇게 처리합니다.

- 이미 기록된 내용과 부딪히는 사실, 추정한 사실을 먼저 보여 주고 한 번에 확인받습니다.
- 사실마다 ID, 짧은 인용, 말한 사람, 시점, 확실도(`confirmed` 또는 `inferred`), 출처 파일을 붙여 `00-Project/Decision-Log.md`에 추가합니다.
- 회의마다 결정, 할 일, 남은 질문을 담은 기록을 `30-Workshops/<날짜>-<회의>-notes.md`로 씁니다.

산출물은 전문이 아니라 Decision-Log를 근거로 씁니다. 추정한 사실은 확인받기 전까지 산출물에 `Unverified: ...`로 표시됩니다. 항목 형식은 `harness/reference/evidence-rules.md`에 있습니다.

## 3. Discovery 후 범위 갱신

워크샵이 끝나면 어떤 Task를 넣고 뺄지, 이유와 함께 말합니다.
예: "Mark the Problem Management tasks n/a; the customer moved them to phase 2."

Skill이 `update-scope`를 실행해 Task ID별로 `in scope`, `candidate`, `n/a`를 바꾸고, 이유를 `00-Project/Decision-Log.md`에 남깁니다. 범위 변경은 모두 로그에 이유가 남습니다.

## 4. 산출물 초안 작성

예: "Draft the project charter."

`sn-deliverable`은 다음 순서로 진행합니다.

1. Now Create 템플릿을 찾습니다. 정확한 이름을 먼저 보고, 없으면 색인을 검색합니다. 후보가 여럿이면 보여주고 묻습니다.
2. `20-Deliverables/`에 골격 파일을 만듭니다. 채울 칸마다 `<!-- fill -->` 표시가 있습니다.
3. 프로젝트 위키에 있는 내용으로만 칸을 채웁니다. 위키에 없는 내용은 `[TBD: <누가> <무엇을>]`으로 남깁니다. 결정 로그나 요구사항 목록 같은 외부 문서를 알려 주면, 쓸 사실을 하나씩 출처와 함께 `00-Project/Decision-Log.md`에 먼저 옮긴 뒤 사용합니다. 회의 전문은 먼저 `sn-meeting-notes`로 정리합니다. 출처끼리 내용이 다르면 멈추고 어느 쪽이 맞는지 묻습니다.
4. 검증기를 돌리고 오류를 고칩니다. 최대 3회입니다.
5. 새 리뷰어가 템플릿의 품질 체크리스트로 점수를 매기고, 지어낸 것처럼 보이는 사실을 찾아냅니다. 리뷰어가 쓴 원문 그대로 초안 옆에 `<산출물>.review.md`로 저장됩니다.
6. 해당 `10-Plan` Task 노트의 진행 상태를 `not started`에서 `in progress`로 바꿉니다. `done`은 승인 후 사람이 정합니다.

상태는 `draft` → `validated` → `reviewed` 순서로 바뀝니다. `approved`는 사람만 설정하고, 고객 서명은 `customer_signoff`에 따로 기록합니다.

## 5. 승인

초안과 `.review.md`를 읽고 `[TBD]`를 모두 해결한 뒤, 직접 `status: approved`와 `approver`를 적습니다. 번들은 아무것도 승인하지 않습니다.

## 6. 다음 할 일 확인

예: "What is next on the project?"

`sn-next-steps`는 읽기만 합니다. 담당자별 다음 Task, 아직 없는 산출물, 범위 결정이 남은 Task를 보여줍니다. Phase를 붙이면 범위가 좁아집니다. 예: "What is next in Plan?"

## 페르소나 Agent 쓰기

역할 관점이 필요할 때 Agent를 지정합니다. 예: "Use sn-pm to plan this week", "Ask sn-test-lead which test deliverables are missing." Agent는 자기 역할이 Responsible이나 Accountable인 Task만 다루고, 작업은 모두 위 sn-* skill로 합니다.

## 명령줄로 쓰기 (Claude 없이)

번들 위치와 등록부 위치를 잡아 주는 실행 파일을 거쳐 실행합니다.

```
py -3 "$HOME\.sn-delivery\bundle\run.py" <명령> ...
```

| 명령 | 하는 일 |
|---|---|
| `init --answers <파일> --dest <폴더>` | 프로젝트 위키 생성 |
| `validate <파일 또는 위키> [--write-status]` | 산출물, 브리프, 위키 전체 검증 |
| `update-scope <위키> --changes <json 파일> --reason "<이유>"` | Task 범위 변경과 이유 기록 |
| `deliverable <위키> "<이름>"` | 산출물 골격 생성 |
| `workshop <위키> "<이름>"` | 워크샵 브리프 골격 생성 |
| `next <위키> [--phase <phase>]` | 다음 Task와 빠진 항목 표시 |
| `log <위키> [--type ...] [--certainty ...] [--grep <텍스트>] [--id <ID> ...]` | 긴 Decision-Log 읽기: 항목당 한 줄, 필터, ID로 전체 항목 |

종료 코드: 0 정상, 1 검증 실패 또는 이름이 하나로 정해지지 않음, 2 사용법이나 설정 오류.

## 지켜야 할 것

- 고객 프로젝트마다 위키 하나. 고객 위키끼리 내용을 복사하지 마세요. 검증기가 등록된 다른 고객사 이름을 잡아냅니다.
- 비밀번호, 키, 토큰은 어떤 파일에도 넣지 않습니다. 자격 증명처럼 보이는 문장도 검증기가 거부합니다.
- 사실을 지어내지 않습니다. `[TBD: <누가> <무엇을>]`로 남기고 해당 담당자와 해결합니다.
- 지식은 직접 가진 Now Create 노트로 만듭니다. 만들어진 `knowledge/`, `skeletons/`, `index.json`은 공개하지 않습니다.
