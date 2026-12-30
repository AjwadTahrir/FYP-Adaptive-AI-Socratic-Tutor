"""Moves synthetic learners through the Klass API. No real participant data."""
from sqlalchemy import select

from app.models import Participant

SKILLS = ("classes", "quantifiers", "anchors", "groups")


class Klass:
    def __init__(self, client, factory):
        self.c, self.factory, self.clock = client, factory, 1_000_000

    def h(self, code):
        return {"X-Participant": code}

    def join(self, code="REGEX2027"):
        r = self.c.post("/participants", json={"study_code": code, "consent": True, "year_of_study": 2,
                                               "prior_experience": "some"})
        assert r.status_code == 201, r.text
        return r.json()["participant_id"]

    def get(self, who, path, status=200):
        r = self.c.get(path, headers=self.h(who))
        assert r.status_code == status, r.text
        return r.json()

    def post(self, who, path, body=None, status=None):
        r = self.c.post(path, headers=self.h(who), json=body or {})
        assert r.status_code == status if status else r.status_code < 300, r.text
        return r.json()

    def lessons(self, who):
        for s in SKILLS:
            self.post(who, "/lesson/complete", {"skill": s})

    def test(self, who, kind):
        return self.post(who, f"/tests/{kind}/attempts", {"answers": {}})

    def to_practice(self, allocation=None):
        who = self.join()
        self.lessons(who)
        self.test(who, "pre")
        if allocation:                          # tests choose the version; the app never lets anyone do so
            with self.factory() as db:
                p = db.get(Participant, who)
                p.skill_allocation, p.allocation_block = allocation, 1000 + p.seq
                db.commit()
        return who

    def skip_to(self, who, skill):
        for s in SKILLS[:SKILLS.index(skill)]:
            sid = self.post(who, "/sessions", {"skill": s})["session_id"]
            self.post(who, f"/sessions/{sid}/end")
        return self.post(who, "/sessions", {"skill": skill})

    def turn(self, who, sid, seconds=20, status=None, **body):
        start, self.clock = self.clock, self.clock + seconds * 1000
        return self.post(who, f"/sessions/{sid}/turns", {**body, "client_shown_at": start,
                                                         "client_submitted_at": self.clock}, status)

    def rows(self, model, *order):
        with self.factory() as db:
            return list(db.scalars(select(model).order_by(*order)))
