"""Профиль пользователя: диалоги, активный контекст и настройки."""

from typing import Literal

from pydantic import BaseModel, Field

from models.dialog import Dialog
from models.roles import RoleId


class UserSettings(BaseModel):
    """Настройки, которые действуют на новые диалоги."""

    default_role: RoleId = RoleId.ASSISTANT


class PendingAction(BaseModel):
    """Незавершённое действие, например ожидание нового имени диалога."""

    type: Literal["rename_dialog"]
    dialog_id: str


class UserProfile(BaseModel):
    user_id: int
    dialogs: list[Dialog] = Field(default_factory=list)
    active_dialog_id: str | None = None
    settings: UserSettings = Field(default_factory=UserSettings)
    pending_action: PendingAction | None = None

    def get_dialog(self, dialog_id: str) -> Dialog | None:
        for dialog in self.dialogs:
            if dialog.id == dialog_id:
                return dialog
        return None

    def get_active_dialog(self) -> Dialog | None:
        if not self.active_dialog_id:
            return None
        return self.get_dialog(self.active_dialog_id)
