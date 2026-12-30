# Improvement register

**Improvement:** A reconciliation check at claim and batch grain.

**Current limitation:** Connectivity alone cannot detect duplicate or missing financial movements.

**Proposed solution:** Compare independently specified counts and signed totals before and after replaying the five-claim fixture; reconcile rejected payments separately.

**Business value:** Prevent inflated reimbursement or a false recovery opportunity from reaching a reviewer.

**Technical impact:** Add fixture assertions alongside the loader, not more infrastructure.

**Implementation complexity:** Low for the five-claim dataset.

**Additional cost:** None.

**Priority:** High.

**Recommended implementation phase:** 1.

**Approval status:** In roadmap; deferred until Phase 1 is authorized.
