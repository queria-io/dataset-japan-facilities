with geocoded as (
    select address, latitude, longitude,
        case
            when coordinates_level in ('larger_section_town', 'chome', 'small_administrative_unit') then 3
            when coordinates_level in ('block_number', 'residence_number', 'land_number', 'parent_land_number') then 8
        end as level
    from {{ ref('int_geocode') }}
    where {{ jff_in_japan('latitude', 'longitude') }}
),
located as (
    select p.* replace (
        case when g.level is not null then g.latitude else try_cast(p.lat as double) end as lat,
        case when g.level is not null then g.longitude else try_cast(p.lng as double) end as lng,
        case when g.level is not null then g.level
             when p.lat is not null and p.lng is not null then try_cast(p.geocoding_level as integer)
        end as geocoding_level
    )
    from {{ ref('stg_permit') }} as p
    left join geocoded as g on g.address = p.geocode_address
)
{{ jff_permit('located', with_origin=true) }}
