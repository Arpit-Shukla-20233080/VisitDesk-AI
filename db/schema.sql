CREATE TABLE IF NOT EXISTS customers (
  id text PRIMARY KEY, name text NOT NULL, do_not_call boolean NOT NULL DEFAULT false
);
CREATE TABLE IF NOT EXISTS technicians (id text PRIMARY KEY, name text NOT NULL);
CREATE TABLE IF NOT EXISTS visits (
  service_day date NOT NULL, id text NOT NULL, customer_id text NOT NULL REFERENCES customers,
  original_tech text REFERENCES technicians, original_window text,
  status text NOT NULL, reason text NOT NULL, PRIMARY KEY(service_day, id),
  UNIQUE(service_day, customer_id)
);
CREATE TABLE IF NOT EXISTS waiting_list (
  service_day date NOT NULL, visit_id text NOT NULL, position int NOT NULL,
  windows text[] NOT NULL, PRIMARY KEY(service_day, visit_id), UNIQUE(service_day, position),
  FOREIGN KEY(service_day, visit_id) REFERENCES visits
);
CREATE TABLE IF NOT EXISTS batches (id uuid PRIMARY KEY, service_day date NOT NULL);
CREATE TABLE IF NOT EXISTS call_responses (
  batch_id uuid REFERENCES batches, visit_id text, turn int,
  kind text NOT NULL, response text, PRIMARY KEY(batch_id, visit_id, turn)
);
CREATE TABLE IF NOT EXISTS schedule (
  service_day date NOT NULL, technician_id text REFERENCES technicians,
  slot text CHECK (slot IN ('09-11','11-13','14-16','16-18')),
  visit_id text NOT NULL, dispatchable boolean NOT NULL,
  PRIMARY KEY (service_day, technician_id, slot),
  UNIQUE (service_day, visit_id),
  FOREIGN KEY(service_day, visit_id) REFERENCES visits
);
CREATE TABLE IF NOT EXISTS outbox (
  id text PRIMARY KEY, payload jsonb NOT NULL, delivered boolean NOT NULL DEFAULT false
);
