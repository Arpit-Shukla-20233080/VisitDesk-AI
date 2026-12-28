SELECT t.name AS technician, s.slot, v.id AS visit, c.name AS customer, v.status
FROM schedule s
JOIN technicians t ON t.id = s.technician_id
JOIN visits v ON (v.service_day, v.id) = (s.service_day, s.visit_id)
JOIN customers c ON c.id = v.customer_id
WHERE s.service_day = (now() AT TIME ZONE 'Asia/Kolkata')::date + 1
  AND s.dispatchable AND NOT c.do_not_call
ORDER BY t.name, s.slot;
