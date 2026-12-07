"""
Zustandsmaschine einer offenen Frage-Karte (reine Logik, ohne GUI).

States:
    question           Frage sichtbar
    answer_manual      Spielleiter hat A gedrückt, Punkte noch offen
    answer_post_score  Punkte vergeben, Antwort sichtbar bis zur nächsten Taste
    closed             Karte ist fertig, alle weiteren Tasten werden ignoriert

`handle_key()` liefert ein `Result`, das die Board-Szene in Animation/Audio übersetzt.
"""

from dataclasses import dataclass

import resources as r

STOP_AUDIO = "stop_audio"
SHOW_ANSWER = "show_answer"
BACK_TO_QUESTION = "back_to_question"
AWARD = "award"
NOBODY = "nobody"
CLOSE = "close"
IGNORE = "ignore"


@dataclass
class Result:
    action: str
    team: int | None = None
    then_show_answer: bool = False


class CardState:
    def __init__(self, has_answer):
        self.has_answer = has_answer
        self.state = "question"

    def handle_key(self, char, keysym, num_teams):
        team = r.key_to_team_index(char, num_teams)
        nobody = r.is_nobody_key(char, keysym, num_teams)

        if self.state == "closed":
            return Result(IGNORE)

        if self.state == "answer_post_score":
            self.state = "closed"
            return Result(CLOSE)

        if self.state == "answer_manual":
            if team is not None:
                self.state = "answer_post_score"
                return Result(AWARD, team)
            if nobody:
                self.state = "answer_post_score"
                return Result(NOBODY)
            self.state = "question"
            return Result(BACK_TO_QUESTION)

        # state == "question"
        if keysym == "space":
            return Result(STOP_AUDIO)
        if keysym in ("a", "A") and self.has_answer:
            self.state = "answer_manual"
            return Result(SHOW_ANSWER)
        if team is not None or nobody:
            self.state = "answer_post_score" if self.has_answer else "closed"
            if team is not None:
                return Result(AWARD, team, self.has_answer)
            return Result(NOBODY, None, self.has_answer)
        return Result(IGNORE)
