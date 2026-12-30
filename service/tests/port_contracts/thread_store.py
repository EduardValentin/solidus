ALFA = "ALFA"
BRAV = "BRAV"
COMPANIES = (ALFA, BRAV)


def test_messages_are_read_oldest_first(thread_store, run_id):
    first = thread_store.add(ALFA, "What was revenue?", None, run_id(ALFA))
    second = thread_store.add(ALFA, "Who runs it?", None, run_id(ALFA))

    assert thread_store.messages(ALFA) == [first, second]
    assert (first.company, first.text, first.question_id) == (ALFA, "What was revenue?", None)
    assert first.id < second.id and first.sent_at <= second.sent_at


def test_a_history_holds_only_its_company(thread_store, run_id):
    mine = thread_store.add(ALFA, "Mine?", None, run_id(ALFA))
    thread_store.add(BRAV, "Theirs?", None, run_id(BRAV))

    assert thread_store.messages(ALFA) == [mine]


def test_a_follow_up_keeps_its_question(thread_store, run_id):
    question = thread_store.add(ALFA, "What was revenue?", None, run_id(ALFA))
    thread_store.add(ALFA, "And the year before?", question.id, run_id(ALFA))

    assert [message.question_id for message in thread_store.messages(ALFA)] == [None, question.id]


def test_a_message_sent_again_keeps_its_id_and_gets_the_new_run(thread_store, run_id):
    question = thread_store.add(ALFA, "What was revenue?", None, run_id(ALFA))
    later = thread_store.add(ALFA, "Who runs it?", None, run_id(ALFA))
    new_run = run_id(ALFA)

    again = thread_store.sent_again(question.id, new_run)

    assert (again.id, again.text, again.run_id) == (question.id, question.text, new_run)
    assert again.sent_at >= later.sent_at
    assert thread_store.messages(ALFA) == [again, later]


def test_retry_preserves_projection_scope(thread_store, run_id):
    question = thread_store.add(ALFA, "Why this assumption?", None, run_id(ALFA), "projection")

    again = thread_store.sent_again(question.id, run_id(ALFA))

    assert again.scope == thread_store.messages(ALFA)[0].scope == "projection"
