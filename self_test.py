"""Headless self-test of the non-UI logic (uses a temporary database). Run: python tools/self_test.py"""
import os
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.environ["SSA_DATA_DIR"] = tempfile.mkdtemp(prefix="ssa_test_")

import numpy as np  # noqa: E402
import cv2  # noqa: E402
import database, login, staff, attendance, admin, reports, face_engine, cloud_sync  # noqa: E402

passed = 0


def check(name, cond):
    global passed
    print(("PASS  " if cond else "FAIL  ") + name)
    if not cond:
        sys.exit(1)
    passed += 1


database.init_db()
check("default admin created, hashed (no plain text)",
      database.query_one("SELECT password_hash FROM admins")["password_hash"] != "Admin@123")
check("valid admin login", login.authenticate("admin", "Admin@123"))
check("invalid admin login rejected", not login.authenticate("admin", "wrong"))

rng = np.random.default_rng(1)


def fake_face(seed):
    r = np.random.default_rng(seed)
    base = cv2.GaussianBlur((r.random((120, 120)) * 255).astype(np.uint8), (0, 0), 2.5)
    return base


def sample_set(seed, n=6):
    base = fake_face(seed)
    out = []
    for _ in range(n):
        noisy = np.clip(base.astype(np.int16) + rng.integers(-6, 7, base.shape), 0, 255).astype(np.uint8)
        out.append(face_engine.describe(noisy))
    return out


a, b = sample_set(10), sample_set(20)
enc = face_engine.encode_samples(a)
check("template encode/decode round trip", face_engine.decode_samples(enc).shape == (6, face_engine.DESC_DIM))

good = {"staff_id": "SA001", "name": "Harish", "email": "harish@gmail.com", "department": "Computer Science"}
for bad, msg in (({**good, "staff_id": ""}, "empty id"), ({**good, "name": ""}, "empty name"),
                 ({**good, "email": "nope"}, "bad email")):
    try:
        staff.add_staff(bad, enc, None)
        check("reject " + msg, False)
    except staff.StaffError:
        check("reject " + msg, True)
try:
    staff.add_staff(good, None, None)
    check("reject missing face", False)
except staff.StaffError:
    check("reject missing face", True)
staff.add_staff(good, enc, b"\xff\xd8fake")
try:
    staff.add_staff({**good, "staff_id": "sa001"}, enc, None)
    check("duplicate staff id (case-insensitive) rejected", False)
except staff.StaffError:
    check("duplicate staff id (case-insensitive) rejected", True)
staff.add_staff({**good, "staff_id": "SA002", "name": "Meena", "email": "m@x.com"}, face_engine.encode_samples(b))

g = face_engine.get_gallery()
g.reload()
probe_a = face_engine.describe((fake_face(10).astype(np.int16) + rng.integers(-6, 7, (120, 120))).clip(0, 255).astype(np.uint8))
m = g.identify(probe_a)
check("recognises registered face as SA001", m is not None and m[0] == "SA001")
unknown = face_engine.describe(fake_face(99))
print("      distances: match=%.3f  unknown-best=%.3f  (threshold %.2f)" % (
    m[2], g._ranked(unknown)[0][0], face_engine.config.FACE_DISTANCE_THRESHOLD))
check("unknown face not matched", g.identify(unknown) is None)
check("duplicate-face detection", g.find_duplicate(sample_set(10)) is not None and g.find_duplicate(sample_set(77)) is None)

r1 = attendance.mark_attendance("SA001", "FACE")
r2 = attendance.mark_attendance("SA001", "FACE")
check("first attendance marked PRESENT", r1["result"] == "marked" and r1["record"]["status"] == "PRESENT")
check("second attendance = Already Marked", r2["result"] == "duplicate")
check("only one record stored", len(attendance.records_for_staff("SA001")) == 1)
check("new records are sync pending", r1["record"]["sync_status"] == "pending")
attendance.set_status("SA002", database.today_str(), "LEAVE")
s = admin.dashboard_summary()
check("dashboard summary", (s["total"], s["present"], s["leave"], s["absent"]) == (2, 1, 1, 0))

staff.update_staff("SA001", {**good, "name": "Harish K"})
check("edit staff", staff.get_staff("SA001")["name"] == "Harish K")
staff.set_active("SA001", False)
check("soft delete keeps record", staff.get_staff("SA001")["is_active"] == 0)
g.reload()
check("inactive staff removed from recognition", all(e[0] != "SA001" for e in g.entries))
check("inactive staff cannot mark attendance", attendance.mark_attendance("SA001")["result"] == "error")

rows = reports.attendance_report("2000-01-01", "2100-01-01")
check("report + csv export", len(rows) == 2 and os.path.isfile(reports.export_csv(rows)))
check("pending records counted", database.count_pending() > 0)
cs = cloud_sync.CloudSync()
cs.db_url = cs.project_id = cs.auth = cs.api_key = ""
check("cloud sync refuses when not configured (no fake sync)",
      (not cs.configured) and cs.sync_all()[2] == "Cloud not configured" and database.count_pending() > 0)

# Real HTTP round trip against a local mock Firebase Realtime Database to verify payloads + sync_status=synced
import http.server, threading, json  # noqa: E402
received = {}


class H(http.server.BaseHTTPRequestHandler):
    def do_PATCH(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        received[self.path] = body
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b"{}")

    def log_message(self, *a):
        pass


srv = http.server.HTTPServer(("127.0.0.1", 0), H)
threading.Thread(target=srv.serve_forever, daemon=True).start()
cs.db_url, cs.auth = f"http://127.0.0.1:{srv.server_port}", "test-auth"
res = cs.sync_all()
check("sync pushes staff + attendance to Firebase REST API", res[2] is None and res[0] == 2 and res[1] == 2
      and "/staff.json?auth=test-auth" in received and "/attendance.json?auth=test-auth" in received)
check("records marked synced afterwards", database.count_pending() == 0)
check("face templates stored in Firebase payload",
      "face_data" in next(iter(received["/staff.json?auth=test-auth"].values())))
srv.shutdown()
print(f"\nAll {passed} checks passed.")
