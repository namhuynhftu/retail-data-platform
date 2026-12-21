{% test unique_combination(model, columns) %}
-- Composite-key uniqueness. Written locally rather than pulling in dbt_utils: one macro
-- beats a package dependency that has to be fetched over the network at build time.
select {{ columns | join(', ') }}, count(*) as n
from {{ model }}
group by {{ range(1, columns | length + 1) | join(', ') }}
having count(*) > 1
{% endtest %}
