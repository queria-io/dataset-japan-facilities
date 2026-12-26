{# name に営業者の氏名・法人名が入っていないこと。
   営業者名の欄を施設名として読むと、法人の営業者が会社名のまま並び、会社名の割合が大きく上がる。
   施設名の入っている取得元では最大 17%、営業者名の入っていた取得元では 36〜50% だった（2026-12-27）。
   止まったら配布元の列を確かめ、営業者名なら pipelines/food.py の OPERATOR_IN_NAME に取得元を足す。 #}

select
    source,
    count(*) as named,
    avg(regexp_matches(name, '株式会社|有限会社|合同会社|合資会社|㈱|㈲|（株）|（有）|\(株\)|\(有\)')::int) as company_ratio
from {{ ref('permit') }}
where name is not null
group by source
having count(*) >= 100 and company_ratio > 0.3
