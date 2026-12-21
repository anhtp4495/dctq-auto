"""Các nhiệm vụ luồng Tổng hợp (thao tác lần lượt trên danh sách tài khoản)."""

from dctq_auto.tasks.common.accounts import GameAccount as GeneralAccount, load_accounts


__all__ = ["GeneralAccount", "load_accounts"]
