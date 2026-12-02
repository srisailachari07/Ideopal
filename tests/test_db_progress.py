import db
import progress

SYL = {"topics": [{"id": 1, "title": "A"}, {"id": 2, "title": "B"}, {"id": 3, "title": "C"}]}


def test_student_is_found_again_by_roll_number():
    a = db.get_or_create_student("Asha", " 21ab1a0401 ")
    b = db.get_or_create_student("Someone else", "21AB1A0401")
    assert a["id"] == b["id"] and b["roll_no"] == "21AB1A0401"


def test_choice_is_saved():
    s = db.get_or_create_student("Asha", "R1")
    db.save_choice(s["id"], "ECE", "Embedded Systems", {"title": "Idea"})
    s = db.get_student(s["id"])
    assert s["domain"] == "Embedded Systems" and s["idea"]["title"] == "Idea"


def test_only_first_topic_unlocked_at_start():
    s = db.get_or_create_student("Asha", "R1")
    st = progress.topic_status(s["id"], "Embedded Systems", SYL)
    assert [t["unlocked"] for t in st] == [True, False, False]


def test_fail_does_not_unlock_and_pass_does():
    s = db.get_or_create_student("Asha", "R1")
    db.save_attempt(s["id"], "D", 1, [], [], 40, False)
    st = progress.topic_status(s["id"], "D", SYL)
    assert not st[1]["unlocked"] and st[0]["attempts"] == 1
    db.save_attempt(s["id"], "D", 1, [], [], 60, True)
    st = progress.topic_status(s["id"], "D", SYL)
    assert st[1]["unlocked"] and st[0]["best"] == 60 and st[0]["attempts"] == 2


def test_later_fail_does_not_remove_a_pass():
    s = db.get_or_create_student("Asha", "R1")
    db.save_attempt(s["id"], "D", 1, [], [], 80, True)
    db.save_attempt(s["id"], "D", 1, [], [], 10, False)
    assert progress.topic_status(s["id"], "D", SYL)[0]["passed"]


def test_all_passed_needs_every_topic():
    s = db.get_or_create_student("Asha", "R1")
    for t in (1, 2):
        db.save_attempt(s["id"], "D", t, [], [], 90, True)
    assert not progress.all_passed(progress.topic_status(s["id"], "D", SYL))
    db.save_attempt(s["id"], "D", 3, [], [], 90, True)
    assert progress.all_passed(progress.topic_status(s["id"], "D", SYL))


def test_progress_of_two_students_is_separate():
    a = db.get_or_create_student("A", "R1")
    b = db.get_or_create_student("B", "R2")
    db.save_attempt(a["id"], "D", 1, [], [], 90, True)
    assert not progress.topic_status(b["id"], "D", SYL)[0]["passed"]


def test_demo_and_real_progress_are_kept_apart():
    import foundation
    assert foundation.track_key("X", "demo") != foundation.track_key("X", "live")
    assert foundation.track_key("X", "live") == foundation.track_key("X", "saved")
