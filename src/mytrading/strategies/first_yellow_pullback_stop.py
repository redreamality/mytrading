from __future__ import annotations

from mytrading.stoploss import (
    CompositeStopLoss,
    TickStopLoss,
    YellowLineConfirmStopLoss,
)


class FirstYellowPullbackStopLoss(CompositeStopLoss):
    def __init__(
        self,
        *,
        anchor: str,
        tick_buffer: float,
        use_close: bool,
        yellow_confirm_days: int,
    ) -> None:
        self.anchor_key = "entry_buy_bar_low" if anchor == "buy_bar" else "entry_low"
        self.tick_buffer = tick_buffer
        super().__init__(
            [
                TickStopLoss(
                    tick_buffer=tick_buffer,
                    anchor_key=self.anchor_key,
                    fallback_key="entry_low",
                    use_close=use_close,
                ),
                YellowLineConfirmStopLoss(yellow_confirm_days),
            ]
        )


def build_first_yellow_pullback_stop(
    *,
    anchor: str,
    tick_buffer: float,
    use_close: bool,
    yellow_confirm_days: int,
) -> FirstYellowPullbackStopLoss:
    return FirstYellowPullbackStopLoss(
        anchor=anchor,
        tick_buffer=tick_buffer,
        use_close=use_close,
        yellow_confirm_days=yellow_confirm_days,
    )
