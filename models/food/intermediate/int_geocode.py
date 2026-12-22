"""座標が欠けた施設について、同じ所在地は一度だけ問い合わせる。"""

from pipelines import geocode


def model(dbt, session):
    addresses = (
        dbt.ref("stg_permit")
        .filter("geocode_address is not null")
        .project("geocode_address")
        .distinct()
        .order("geocode_address")
    )
    return geocode.geocode([address for (address,) in addresses.fetchall()])
