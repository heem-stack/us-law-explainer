"""make_engine must enable pool_pre_ping -- full batch runs hold a connection
idle for 20-170+s per section while the LLM drafts, and Neon closes
connections that sit idle too long. Without pre-pinging, the real full run
died hours in with "SSL connection has been closed unexpectedly"."""
from drafting.db import make_engine


def test_make_engine_enables_pool_pre_ping():
    engine = make_engine("sqlite:///:memory:")

    assert engine.pool._pre_ping is True
