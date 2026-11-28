# 충돌 회피 알고리즘 비교 (APF · Bug2 · DWA)

2차원 평면에서 이동체가 장애물을 피해 목적지에 도달하는 세 방식(인공 포텐셜 필드,
Bug2, 동적 창 접근법)을 같은 조건에서 비교한다. 계획은 [ROADMAP.md](ROADMAP.md),
작업 규칙은 [project_guidelines.md](project_guidelines.md)에 있다.

> 진행 중이다. 아래 내용은 지금까지 구현한 부분(지도 생성, 시뮬레이터, APF, Bug2, DWA)만 다룬다.
> 알고리즘 구현과 본 실험은 단계가 끝날 때마다 이 문서에 추가한다.

## 환경

- Python 3.13에서 확인했다. 시뮬레이터, 알고리즘, 튜닝은 표준 라이브러리만 쓴다.
- 그림을 그리는 `plot_traj.py`, `plot_results.py`만 matplotlib이 필요하다 (3.10.3에서 확인).

```bash
pip install matplotlib
```
- 모든 명령은 `personal_project/` 폴더에서 실행한다.

```bash
cd personal_project
```

## 구성

```plaintext
src/mapgen.py          시드 기반 랜덤 지도 생성 + 풀이 가능성 검사
src/sim.py             시뮬레이터 (이동체, 충돌 판정, 실행 루프)
src/algo_straight.py   직진 더미 알고리즘 (시뮬레이터 검증용)
src/algo_apf.py        인공 포텐셜 필드 (APF)
src/tune_apf.py        APF 파라미터 탐색 (튜닝 시드만 사용)
src/algo_bug2.py       Bug2 (연속 공간)
src/tune_bug2.py       Bug2 파라미터 탐색 (튜닝 시드만 사용)
src/algo_dwa.py        동적 창 접근법 (DWA) v1
src/algo_dwa2.py       DWA v2 (막혔을 때 정지하는 결함 수정)
src/compare_dwa_fix.py      수정안 비교 (튜닝 시드)
src/compare_dwa_versions.py 같은 지도에서 v1·v2 비교
src/tune_dwa.py        DWA 파라미터 탐색 (튜닝 시드만 사용, 병렬)
src/plot_traj.py       대표 궤적 그림 생성 (matplotlib 필요)
src/reference.py       A* 기준 최단 경로 길이 (비교 대상 아님, 자 역할)
src/run_experiment.py  본실험 실행기 (이어 돌리기, 타이밍 모드)
src/summarize.py       결과 CSV 요약 (Wilson 구간, McNemar)
src/run_sweep.py       난이도 스윕 (cluttered 장애물 수 20~60)
src/plot_results.py    본실험·스윕 그래프 (matplotlib 필요)
src/analyze_failures.py  타임아웃 원인 진단
src/build_demo.py      실패 사례 애니메이션 HTML 생성 (demo_template.html 사용)
demo/failure_cases.html  실패 사례 데모 (브라우저로 열기)
results/               본실험·타이밍·스윕 CSV와 요약
figures/               생성된 그림 (fig_wall.png, fig_traj_*.png)
src/check_straight.py  직진 더미를 평가 시드에서 돌려 보는 점검 스크립트
tests/test_sim.py      시뮬레이터 단위 테스트
tests/test_apf.py      APF 단위 테스트
tests/test_bug2.py     Bug2 단위 테스트
tests/test_dwa.py      DWA 단위 테스트
tests/test_dwa2.py     DWA v2 단위 테스트
tests/test_reference.py   A* 기준선 테스트
tests/test_summarize.py   요약 통계 함수 테스트
tests/test_sweep.py       스윕 시드 분리·지도 수 테스트
```

## 실행

### 1. 테스트

```bash
python -m unittest discover -s tests -v
```

41개 테스트가 모두 `ok`여야 한다. 수 초 걸린다.

### 2. 지도 생성 확인

```bash
python src/mapgen.py
```

평가 시드(1000~1299)로 유형별 지도를 만들고, 채택·거부된 지도 수와 평균 장애물 수를
출력한다. 약 40초 걸린다. 같은 시드는 항상 같은 지도를 만든다.

### 3. 시뮬레이터 점검 (직진 더미)

```bash
python src/check_straight.py
```

장애물을 무시하고 직진하는 알고리즘을 평가 지도에서 돌려 도착·충돌 수를 출력한다.
약 40초 걸린다. 장애물이 많을수록 충돌이 늘어나는지 보면 시뮬레이터가 맞게
동작하는지 확인할 수 있다.

### 4. APF 파라미터 탐색

```bash
python src/tune_apf.py
```

튜닝 시드(0~49) 147개 지도에서 `k_rep` 6가지 × `d0` 4가지를 돌려 설정마다 도착·충돌·
타임아웃 수를 출력한다. 수 분 걸린다. 마지막 줄의 `best`가 확정값 선택 근거다.
확정값은 `src/algo_apf.py`의 `K_REP`, `D0`에 적혀 있다(`K_REP=2.5`, `D0=12`). 평가 시드는
쓰지 않는다.

### 5. Bug2 파라미터 탐색

```bash
python src/tune_bug2.py
```

튜닝 시드 147개 지도에서 `hit_dist` × `follow_dist` × `leave_tol` 27가지를 돌려 설정마다
도착·충돌·타임아웃 수를 출력한다. 수 분 걸린다. 확정값은 `src/algo_bug2.py`의
`HIT_DIST`, `FOLLOW_DIST`, `LEAVE_TOL`에 적혀 있다(2.0 / 1.0 / 2.0). 평가 시드는 쓰지 않는다.

### 6. DWA 파라미터 탐색

```bash
python src/tune_dwa.py
```

튜닝 시드 147개 지도에서 `beta` × `gamma` × `t_pred` 12가지를 돌려 설정마다 도착·충돌·
타임아웃 수를 출력한다. 워커 프로세스 4개로 병렬 실행하며(`src/tune_dwa.py`의 `WORKERS`),
**1시간 안팎 걸린다** (우리 환경에서 약 64분). 끝나야 결과가 한꺼번에 출력된다. 확정값은
`src/algo_dwa.py`의 `BETA`, `GAMMA`, `T_PRED`에 적혀 있다(1.0 / 2.0 / 1.5). 평가 시드는 쓰지 않는다.

### 7. 대표 궤적 그림

```bash
python src/plot_traj.py
```

`figures/`에 그림 4개를 만든다. 약 10초 걸린다(우리 환경에서 7~8초).

- `fig_wall.png`: 시작-목표 직선에 수직으로 놓인 긴 벽에서 세 알고리즘 비교
- `fig_traj_open.png`, `fig_traj_cluttered.png`, `fig_traj_corridor.png`: 튜닝 시드 3번 지도 하나씩에서
  세 알고리즘 비교

평가 시드 지도는 쓰지 않는다. matplotlib이 없으면 설치 안내를 출력하고 종료한다.

### 8. 본실험 (평가 시드 — 파라미터를 모두 확정한 뒤에만)

본실험은 **1개 프로세스로**, 다른 무거운 작업 없이 돌린다(계산 시간이 지표이므로). 중간에 끊겨도
같은 명령으로 이어진다.

```bash
python src/run_experiment.py --set eval --out results/main.csv
python src/run_experiment.py --set eval --out results/timing.csv --timing
python src/summarize.py results/main.csv --timing results/timing.csv --md results/summary.md
```

`--set tune`으로 바꾸면 튜닝 시드로 같은 파이프라인을 시험할 수 있고, `--limit N`은 유형당 앞의
N개 시드만 쓴다. 예를 들어 파이프라인 시험:

```bash
python src/run_experiment.py --set tune --limit 3 --out smoke.csv
python src/summarize.py smoke.csv
```

(위 시험은 약 10초 걸린다.)

평가 시드 전체(지도 900개, 2682회 실행)는 우리 환경(Intel Core Ultra 5 125H, Python 3.13.5, 프로세스 1개)에서
본실험 약 18분, 타이밍 약 3분 걸렸다. 저장소의 `results/`에는 그 결과(`main.csv`, `timing.csv`, `summary.md`)가
들어 있다. **처음부터 다시 만들려면 먼저 `results/` 폴더를 지우거나 다른 `--out` 경로를 쓴다.** 이미 CSV에 있는
실행은 건너뛰기 때문이다. 도착·충돌·거리·스텝은 같은 값이 나오고 계산 시간만 환경에 따라 달라진다.

### 9. 난이도 스윕

```bash
python src/run_sweep.py --out results/sweep.csv
```

장애물 20~60개의 cluttered 지도(레벨당 40개, 시드 2000부터)에서 세 알고리즘을 한 번씩 실행한다. 우리 환경에서
136초 걸렸다. 본실험처럼 이어 돌릴 수 있으므로, 처음부터 다시 만들려면 기존 CSV를 지우거나 다른 경로를 쓴다.

### 10. 결과 그래프

```bash
python src/plot_results.py
```

`results/main.csv`와 `results/sweep.csv`를 읽어 `figures/`에 `fig_rates.png`, `fig_sweep.png`, `fig_cost.png`,
`fig_path_ratio.png`를 만든다. matplotlib이 필요하다.

### 11. 실패 사례 진단

```bash
python src/analyze_failures.py
```

`results/main.csv`의 타임아웃을 모두 다시 실행해 `results/failures.csv`, `detours.csv`, `failures.md`를 만든다.
워커 4개(`WORKERS`)로 병렬 실행하며 우리 환경에서 약 11분 걸렸다.

### 12. 실패 사례 데모

**보기만 하려면** `demo/failure_cases.html`을 브라우저로 연다. 설치나 서버가 필요 없다. 위의 사례 버튼을 고르고
`재생`을 누르거나 막대를 끌어 스텝을 옮긴다.

다시 만들려면 (11번 결과가 필요하다, 약 10초):

```bash
python src/build_demo.py
```

### 13. 버전 2 (DWA 결함 수정) 재현

위 8~12번은 버전 1이다. 버전 2는 DWA만 `algo_dwa2.py`로 바꾸고 새 지도(평가 시드 3000~3299, 스윕 시드 4000~)를
쓴다. 순서대로 실행한다. 이미 있는 CSV는 이어 돌리므로, 처음부터 다시 만들려면 `results/v2/`를 지우거나 다른 경로를
쓴다. 괄호는 우리 환경에서 걸린 시간이다.

```bash
python src/compare_dwa_fix.py
```

튜닝 시드에서 v1과 두 수정안을 비교한다 (워커 4개, 약 4분).

```bash
python src/tune_dwa.py --v2
```

수정판을 재튜닝한다 (워커 4개, 약 52분). 확정값은 v1과 같다.

```bash
python src/run_experiment.py --set eval2 --out results/v2/main.csv
python src/run_experiment.py --set eval2 --out results/v2/timing.csv --timing
python src/run_sweep.py --v2 --out results/v2/sweep.csv
python src/summarize.py results/v2/main.csv --timing results/v2/timing.csv --md results/v2/summary.md
```

본실험 약 20분, 타이밍 약 3분, 스윕 약 3분 (프로세스 1개).

```bash
python src/analyze_failures.py --v2
python src/compare_dwa_versions.py
python src/compare_dwa_versions.py --on-v1
python src/plot_results.py --v2
python src/build_demo.py --v2
```

실패 분석 약 9분, v1·v2 비교 약 6분(새 지도), `--on-v1`(원래 지도) 약 8분 (모두 워커 4개). `--on-v1`은
`results/main.csv`(8번 결과)를 읽어 `results/dwa_v2_on_v1_maps.csv`, `.md`를 만든다. 그림은 `figures/v2/`, 데모는 `demo/failure_cases_v2.html`.

## 설정값

| 항목 | 값 | 위치 |
|---|---|---|
| 지도 크기 | 100 × 100 | `mapgen.py` |
| 시작점 → 목표점 | (5, 5) → (95, 95) | `mapgen.py` |
| 이동체 반지름 / 여유 거리 | 1.0 / 0.5 | `mapgen.py` |
| 튜닝 시드 / 평가 시드 | 0~49 / 1000~1299 | `mapgen.py` |
| 시간 간격 / 최대 속도 / 최대 회전 속도 | 0.1 s / 2.0 / 2.0 rad/s | `sim.py` |
| 센서 범위 / 도착 허용 거리 / 최대 스텝 | 15 / 1.5 / 3000 | `sim.py` |
| 지도 경계 | 센서에 가상 원으로 보임 (반지름 2, 간격 1.5, 안쪽 0.15), 나가면 충돌 | `sim.py` |
| APF `k_rep` / `d0` | 2.5 / 12.0 (튜닝 시드에서 확정) | `algo_apf.py` |
| Bug2 `hit_dist` / `follow_dist` / `leave_tol` | 2.0 / 1.0 / 2.0 (튜닝 시드에서 확정) | `algo_bug2.py` |
| DWA `beta` / `gamma` / `t_pred` | 1.0 / 2.0 / 1.5 (튜닝 시드에서 확정) | `algo_dwa.py` |
