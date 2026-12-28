// mongosh • select the batch ID printed by the demo to restrict to one run.
db.getSiblingDB("visitdesk").calls.find(
  { "decision.human": true },
  { _id: 0, visit: 1, "decision.reason": 1, "decision.priority": 1, batch: 1 }
).sort({ "decision.priority": 1, visit: 1 })
