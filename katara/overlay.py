"""Local KB overlay: where do crowd-confirmed facts go? (project addition)

KATARA writes every crowd-confirmed fact into the KB, so later jobs reuse it. If that KB is
shared, instance-level facts about the owner's (possibly sensitive) data leak into it.
Each cleaning job here works on a copy of its starting KB; the facts it learned are
`job_kb.enriched` (the overlay) and `job_kb.sensitive_enriched` (the part from sensitive
columns). What happens to the overlay at the end of the job is the policy:

  shared    paper behaviour: everything is promoted into the shared KB
  local     nothing is promoted; every job starts from the original base KB
  promote   promote only facts NOT from sensitive columns (owner-approved reuse)
"""


class KBSession:
    def __init__(self, base, mode="shared"):
        assert mode in ("shared", "local", "promote")
        self.base = base
        self.shared = base.copy()
        self.mode = mode
        self.promoted = 0
        self.promoted_sensitive = 0

    def begin_job(self):
        return (self.base if self.mode == "local" else self.shared).copy()

    def end_job(self, job_kb):
        if self.mode == "local":
            return
        for f in job_kb.enriched:
            sens = f in job_kb.sensitive_enriched
            if self.mode == "promote" and sens:
                continue
            if f[1] == "type":
                self.shared.add_type(f[0], f[2])
            else:
                self.shared.add_fact(*f)
            self.promoted += 1
            self.promoted_sensitive += int(sens)
