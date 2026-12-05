import json, socket, time
from v43_online.sinks import NdjsonPublisher

RES = dict(type="v43", ts="t0", ok=True, readout_mode="Phase", P_V43_pct=43.2, sigma_total_pp=0.59,
           warnings=["SCATTER_WARMUP"], abs_scale_status="UNVERIFIED: no TE reference", config_id="x", nan=float("nan"))


def test_ndjson_publisher_loopback_and_nan_to_null():
    s = socket.socket(); s.bind(("127.0.0.1", 0)); port = s.getsockname()[1]; s.close()
    pub = NdjsonPublisher(port)
    c = socket.create_connection(("127.0.0.1", port)); time.sleep(0.2)
    pub.write(RES)
    msg = json.loads(c.makefile("rb").readline())
    assert msg["P_V43_pct"] == 43.2 and msg["nan"] is None


def test_publisher_refuses_lan_bind():
    import pytest
    with pytest.raises(ValueError):
        NdjsonPublisher(0, host="0.0.0.0")
