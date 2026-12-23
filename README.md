[![hacs_badge](https://img.shields.io/badge/HACS-Custom-orange.svg)](https://github.com/custom-components/hacs)

# 🎉 Anniversary Calculator Sensor for Home Assistant

> 🔥 이 프로젝트는 [GrecHouse/anniversary-calculator](https://github.com/GrecHouse/anniversary-calculator)의 포크 버전입니다.\
> 원본 개발자인 **그렉하우스** 님께 깊은 감사를 드립니다.

홈어시스턴트 커스텀 컴포넌트입니다.\
기념일 D-Day를 센서로 알려줍니다.
- 음력을 지원합니다.
- 등록된 기념일의 양력, 음력을 변환하여 속성값으로 알려줍니다.
- 다가올 기념일 날짜도 알려줍니다.
- 기념일에서 현재 날짜까지의 일자 카운트도 알려줍니다.
- 생일은 세는 나이를 알려줍니다. 표시 여부와 기준일(새해 첫날/설날)을 고를 수 있습니다.
- [Lovelace UI 커스텀 카드](https://github.com/Murianwind/anniversary-lovelace-card)를 이용할 수 있습니다.

## Version history
| Version | Date        |               |
| :-----: | :---------: | ------------- |
| v2.0.2  | 2024.05.18  | Options Flow 검증 추가, __init__ 구조 개선 및 버그 수정 |
| v2.0.1  | 2024.05.18  | Unique ID 입력 필드 추가 및 타이머 로직 안정화 |
| v2.0    | 2024.04.12  | 통합구성요소(Config Flow) 지원 |

## Installation

### _My Home Assistant_ HACS로 설치
- 아래 링크를 클릭해서 이동 후 다운로드 버튼을 눌러 설치하세요.
- 다운로드 후 Home Assistant를 재시작합니다.

[![Open your Home Assistant instance and open a repository inside the Home Assistant Community Store.](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=Murianwind&repository=anniversary_calculator&category=integration)

### HACS 설정을 통한 설치
- HACS > Integrations 메뉴 선택
- 우측 상단 메뉴 버튼 클릭 후 Custom repositories 선택
- Add Custom Repository URL 에 `https://github.com/Murianwind/anniversary_calculator` 입력, \
  Category에 `Integration` 선택 후 ADD
- HACS > Integrations 메뉴에서 우측 하단 + 버튼 누르고 `[KR] Anniversary Calculator Sensor` 검색하여 설치
- Home Assistant 를 재시작합니다.

### 직접 설치
- 이 저장소의 `custom_components/anniversary_calculator` 폴더를 HA 설정 폴더의 `custom_components` 아래에 그대로 복사합니다. (결과: `custom_components/anniversary_calculator/`)
- Home Assistant 를 재시작합니다.
- 설정은 아래 [configuration](#configuration)처럼 통합구성요소 추가 화면에서 합니다. configuration.yaml 설정은 지원하지 않습니다.

## Usage

### configuration
- 설정 > 기기 및 서비스 > 통합구성요소 추가하기
- `기념일` 등으로 검색해서 추가하세요.
- 날짜는 오늘이나 그 이전 날짜만 입력할 수 있습니다(음력은 양력으로 바꾼 날짜 기준). 연도 없는 MM-DD는 해마다 돌아오는 날이라 그대로 받습니다.

### 기념일 종류
- `생일` 을 선택하면 세는 나이(`korean_age`)를 계산합니다.
- 종류에 따라 아이콘이 다르게 보입니다.

### 세는 나이
- 계산: `기준 연도 - 출생 연도 + 1`. 오늘 기준 값입니다.
- `upcoming_count`(N번째)는 다가올 생일이 몇 번째인지입니다. 만 14세라면 15번째 생일을 앞두고 있는 것입니다.
- 오늘의 만 나이는 `international_age` 속성입니다(아래 [만 나이](#만-나이)).
- 설정 화면의 옵션 (생일에만 적용)

| 옵션 | 설명 | 기본값 |
| --- | --- | --- |
| 세는 나이 표시 | 끄면 `korean_age`가 `-`가 됩니다. | 켬 |
| 세는 나이 기준 | `새해 첫날`: 양력 1월 1일에 한 살 늘고 양력 출생 연도로 셉니다.<br>`설날`: 음력 1월 1일에 한 살 늘고 음력 출생 연도로 셉니다. | 새해 첫날 |

- 연도 없는 `MM-DD`로 등록하면 세는 나이를 계산하지 않습니다.

### 만 나이
- 오늘 기준이며, 생일이 지날 때마다 한 살 늘어납니다.
- 음력으로 등록해도 **양력 생년월일** 기준으로 셉니다. 그래서 음력 생일 날과 나이가 늘어나는 날이 다를 수 있습니다.
- 2월 29일생은 평년에 3월 1일부터 한 살 늘어납니다. 기념일 D-Day는 평년에 2월 28일입니다.
- 연도 없는 `MM-DD`로 등록하면 계산하지 않습니다.

### 속성값
- `type` : 기념일 타입 ('anniversary': '기념일',
    'birth': '생일',
    'memorial': '기일',
    'wedding': '결혼기념일',
    'etc': '기타')
- `solar_date` : 양력 변환 날짜
- `lunar_date` : 음력 변환 날짜
- `lunar_date_gapja` : 음력 갑자 형식
- `past_days` : 오늘까지의 지난 날짜 일수
- `upcoming_count` : 다가올 기념일의 연간 카운트
- `upcoming_date` : 다가올 기념일 날짜
- `korean_age` : 세는 나이 (생일이 아니거나, `MM-DD`이거나, 표시를 끄면 `-`)
- `international_age` : 만 나이 (생일이 아니거나 `MM-DD`이면 `-`)
- `is_lunar` : 음력 여부
- `is_mmdd` : MM-DD 형식 여부

## 음력 처리는 korean-lunar-calendar 라이브러리를 이용합니다.
- https://pypi.org/project/korean-lunar-calendar/
