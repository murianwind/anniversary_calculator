DOMAIN = "anniversary_calculator"

MANUFACT   = 'Murianwind'
MODEL = '기념일 계산기'
ATTRIBUTION = 'Provided by Murianwind'

CONF_NAME = 'anniv_name'
CONF_UID = 'anniv_uid'
CONF_DATE = 'anniv_date'
CONF_TYPE = 'anniv_type'
CONF_LUNAR = 'lunar'
CONF_INTERCAL = 'intercalation'
CONF_SHOW_AGE = 'show_korean_age'
CONF_AGE_BASIS = 'korean_age_basis'

# 세는 나이가 늘어나는 날: 새해 첫날(양력 1월 1일) 또는 설날(음력 1월 1일)
AGE_BASIS_NEW_YEAR = 'new_year'
AGE_BASIS_SEOLLAL = 'seollal'
AGE_BASIS = (AGE_BASIS_NEW_YEAR, AGE_BASIS_SEOLLAL)

INTERCALATION = ' (윤달)'

# 기념일 종류 키. 화면 문구는 번역 파일의 selector.anniv_type에서만 관리한다.
ANNIV_TYPE = ('anniversary', 'birth', 'memorial', 'wedding', 'etc')
