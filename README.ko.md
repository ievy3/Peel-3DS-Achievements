<p align="center"><a href="README.md">English</a> · <strong>한국어</strong></p>

# Peel 3DS Achievements

[Peel 3DS](https://github.com/ievy3/Peel-3DS)용 업적 세트와, 이를 판정하는 엔진입니다.

RetroAchievements가 닌텐도 3DS를 지원하지 않기 때문에, 계정과 서버 없이 기기 안에서만
동작하는 업적을 제공합니다. 조건식은 RetroAchievements와 같은 문법을 씁니다
([rcheevos](https://github.com/RetroAchievements/rcheevos) 라이브러리 사용). 나중에
RetroAchievements가 3DS를 지원하면 세트를 옮겨 갈 수 있게 하기 위해서입니다.

**상태: 초기 작업 중.** 엔진은 빌드되고 테스트를 통과합니다. Peel 3DS는 `achievements`
브랜치에서 이 엔진을 씁니다(달성 알림과 일시정지 메뉴의 업적 탭). 아직 릴리스에는 들어 있지
않고, 실제 게임용 세트도 없습니다. 세트 목록은
<https://ievy3.github.io/Peel-3DS-Achievements/>에서 볼 수 있습니다.

## 세트를 기기에 넣는 방법

사이트에서 세트 파일을 받아 기기의 `/data/peel/achievements/sets` 폴더에 넣습니다(폴더가
없으면 만듭니다). Peel 3DS 개발 빌드에서는 게임 목록의 관리 → 업적 세트에서 그 게임의 세트를 직접
받을 수도 있습니다. 이 기능은 아직 Peel 3DS 릴리스에 들어 있지 않습니다. 사용자가 요청할
때에만 사이트에서 세트 목록과 세트 파일을 읽어 오며, 사용자나 기기에 관한 정보는 보내지
않습니다. 어느 방법이든 진행 상황은 기기에만 남습니다.

## 구성

| 경로 | 내용 |
| --- | --- |
| `sets/` | 게임(타이틀)별 업적 세트 |
| `examples/` | 테스트와 양식으로 쓰는 가상의 세트 |
| `engine/` | 세트를 읽어 프레임마다 게임 메모리와 대조하는 C++17 라이브러리 |
| `tools/validate.py` | 세트 파일의 구조 검사 |
| `tools/build_site.py` | 사이트와, 앱이 읽는 세트 목록 `index.json` 생성 |
| `docs/format.md` | 세트 파일 형식 (영문) |
| `docs/authoring.md` | 세트 제작 방법 초안 (영문) |

## 엔진 빌드

CMake 3.16 이상과 C++17 컴파일러가 필요합니다. rcheevos와 nlohmann/json은 구성 단계에서
자동으로 내려받습니다.

```sh
cmake -S . -B build
cmake --build build
ctest --test-dir build --output-on-failure
```

## 아직 없는 것

- 업적이 들어간 Peel 3DS 릴리스: 연결 지점과 화면, 라이브러리에서 세트를 받는 기능은 아직
  개발 빌드에만 있습니다
- 리더보드, 계정, 온라인 비교

## 라이선스

[MIT](LICENSE). 이 저장소의 엔진, 도구, 세트, 사이트 이미지에 적용됩니다. rcheevos(MIT)와
nlohmann/json(MIT)은 엔진을 빌드할 때 내려받으며 각자의 라이선스를 따릅니다.
