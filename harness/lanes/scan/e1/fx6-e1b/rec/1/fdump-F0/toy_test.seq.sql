select 'w_id_seq', last_value, is_called from w_id_seq union all select 't_id_seq', last_value, is_called from t_id_seq
