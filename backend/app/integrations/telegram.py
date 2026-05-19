import logging
from telegram import Bot
from telegram.error import TelegramError

from app.core.config import settings

logger = logging.getLogger(__name__)


def _bot() -> Bot:
    return Bot(token=settings.TELEGRAM_BOT_TOKEN)


async def invite_user(chat_id: str, telegram_user_id: str) -> str | None:
    """Unbans user and returns a single-use invite link."""
    try:
        bot = _bot()
        await bot.unban_chat_member(chat_id=int(chat_id), user_id=int(telegram_user_id))
        link = await bot.create_chat_invite_link(chat_id=int(chat_id), member_limit=1)
        return link.invite_link
    except TelegramError as e:
        logger.error("Telegram invite failed for user %s: %s", telegram_user_id, e)
        return None


async def remove_user(chat_id: str, telegram_user_id: str) -> bool:
    try:
        await _bot().ban_chat_member(chat_id=int(chat_id), user_id=int(telegram_user_id))
        return True
    except TelegramError as e:
        logger.error("Telegram removal failed for user %s: %s", telegram_user_id, e)
        return False


async def send_message(telegram_user_id: str, text: str) -> bool:
    try:
        await _bot().send_message(chat_id=int(telegram_user_id), text=text)
        return True
    except TelegramError as e:
        logger.error("Telegram message failed for user %s: %s", telegram_user_id, e)
        return False
