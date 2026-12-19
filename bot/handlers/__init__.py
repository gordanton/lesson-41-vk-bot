from bot.handlers.callbacks import callback_labeler
from bot.handlers.messages import message_labeler

labelers = (message_labeler, callback_labeler)

__all__ = ("callback_labeler", "labelers", "message_labeler")
