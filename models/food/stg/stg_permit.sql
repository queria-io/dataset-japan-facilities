-- 市名を省略した台帳（奈良市など）でも同名の町を区別できるようにする。
-- 入力に座標がある行は、同じ住所の補完結果とも結合しない。
select *,
    case
        when (lat is null or lng is null) and nullif(trim(address), '') is not null
        then case
            when regexp_matches(trim(address), '^.{2,3}[都道府県]') then trim(address)
            else concat(
                nullif(prefecture, '不明'),
                case when not contains(address, city) and not regexp_matches(trim(address), '^[^市町村郡]{1,8}[市郡]') then nullif(city, '不明') end,
                trim(address)
            )
        end
    end as geocode_address
from {{ ref('raw_permit') }}
