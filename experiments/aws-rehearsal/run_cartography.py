"""Runs Cartography against Moto, turning off only what the simulator does not implement.

Moto has no IAM "service last accessed details"; Cartography retries it with a backoff of
minutes. The step only feeds last-use dates, not the graph shape this rehearsal checks.
Nor EKS access entries, whose failure stops the account sync even in best-effort mode.
Other calls Moto lacks fail fast (see _capped) and are listed in data/cartography.log.

Usage: .venv/bin/python run_cartography.py [cartography options]
"""
import sys

import backoff

# Every AWS call of Cartography is retried with backoff for up to 10 minutes. Against a
# simulator, a missing API never starts working: cap it at 2 tries and 5 s, so the
# best-effort mode records the failure and moves on. Must run before cartography is imported.
_on_exception = backoff.on_exception


def _capped(*args, **kwargs):
    kwargs["max_tries"] = 2
    kwargs["max_time"] = 5
    return _on_exception(*args, **kwargs)


backoff.on_exception = _capped

import cartography.intel.aws.eks as eks  # noqa: E402
import cartography.intel.aws.iam as iam  # noqa: E402

iam.sync_service_last_accessed_details = lambda *args, **kwargs: None
# Moto has no EKS access entries (ListAccessEntries); without this, the account sync stops there.
eks.get_eks_access_entries = lambda *args, **kwargs: []

from cartography.cli import main  # noqa: E402

if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
