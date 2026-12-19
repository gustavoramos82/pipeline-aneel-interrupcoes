select *
from {{ ref('f_interrupcoes') }}
where duracao_horas_soma < 0
   or chi_horas < 0