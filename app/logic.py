import re

BOT_NAME_CALL = re.compile(r"(?i)(?<![\w])(?:вас[её]к|васек|вась|васька)(?![\w])")

def is_bot_name_call(text:str)->bool:
 return bool(BOT_NAME_CALL.search(text or ""))

FC_WORDS=re.compile(r"(?i)(fc mobile|fcm|fcmobile|фк мобайл|фкм|овр|ovr|состав|карта игрока|карточк|обмен|ранг|дивизион|ивент|тактик|дриблинг|пак|квик селл|quick sell|рейтингов|гем|звезд|кампания)")
def is_fc_topic(text:str)->bool:return bool(FC_WORDS.search(text or ""))
def is_conversation_candidate(text: str) -> bool:
    """Return whether a group message contains enough substance for ambient participation."""
    value = (text or "").strip()
    if len(value) < 14 or value.startswith("/"):
        return False
    # Links, bare forwards and one/two-word reactions rarely need an unsolicited reply.
    without_links = re.sub(r"https?://\\S+|t\\.me/\\S+", "", value, flags=re.IGNORECASE).strip()
    if not without_links:
        return False
    words = re.findall(r"[A-Za-zА-Яа-яЁё0-9]+", without_links)
    if len(words) < 3:
        return False
    if re.fullmatch(r"(?i)(?:ок(?:ей)?|ага|угу|ясно|понятно|спасибо|круто|жесть|лол|ахах+)[.!?… ]*", without_links):
        return False
    return True


def is_direct_message(text:str,bot_username:str|None,reply_to_bot:bool)->bool:
 return bool(bot_username and ("@"+bot_username.lower()) in (text or "").lower()) or reply_to_bot
def should_spontaneously_reply(text:str,activity:float,random_value:float,cooldown_elapsed:float,cooldown_seconds:float=120,previous_role:str|None=None,reply_to_human:bool=False)->bool:
 # Participate across topics, but don't interrupt a human-to-human reply chain
 # or speak immediately after the bot itself.
 if previous_role == "assistant" or reply_to_human:
  return False
 if not is_conversation_candidate(text):
  return False
 return cooldown_elapsed>=cooldown_seconds and random_value<max(0.0,min(.5,activity))


FOLLOWUP_START = re.compile(r"(?i)^(?:а\s+)?(?:почему|зачем|как|если|что|где|когда|сколько|какой|какая|какие|какое|и\s+что|и\s+как|а\s+дальше|дальше|понял|понятно|ясно|да|нет|неа|точно|серьёзно|серьезно|то\s+есть|это|он|она|они|там|тогда)\b")

def is_recent_bot_followup(text: str, previous_role: str | None, elapsed: float, window_seconds: float = 120) -> bool:
    """Recognize a short continuation immediately following the bot's reply."""
    value = (text or "").strip()
    if previous_role != "assistant" or elapsed < 0 or elapsed > window_seconds:
        return False
    if not value or len(value) > 140 or value.startswith("/"):
        return False
    return bool(FOLLOWUP_START.search(value))
