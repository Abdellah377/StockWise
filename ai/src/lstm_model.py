"""Shared LSTM that forecasts 7 days of ingredient demand from 28 past days."""

import random

import numpy as np
import torch
from torch import nn


MODEL_VERSION = "lstm-demand-v1"
LOOKBACK = 28
HORIZON = 7
HIDDEN_SIZE = 64
EMBED_SIZE = 8


def set_seed(seed):
    """Fix Python, NumPy, and PyTorch random state so training can be repeated."""
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)
    if torch.cuda.is_available():
        torch.cuda.manual_seed_all(seed)


class DemandLSTM(nn.Module):
    """One LSTM shared by every ingredient.

    consumption: (batch, 28, 1) scaled daily quantities
    ingredient_idx: (batch,) integer id of the ingredient
    horizon_dow: (batch, 7) weekday of each forecast day, Monday = 0.
        Used only when use_calendar is True. Those weekdays are known
        when the forecast is requested, so they are not future measurements.
    output: (batch, 7) scaled quantities for the next 7 days
    """

    def __init__(
        self,
        n_ingredients,
        hidden_size=HIDDEN_SIZE,
        embed_size=EMBED_SIZE,
        horizon=HORIZON,
        use_calendar=False,
    ):
        super().__init__()
        self.hidden_size = hidden_size
        self.embed_size = embed_size
        self.horizon = horizon
        self.use_calendar = use_calendar

        self.lstm = nn.LSTM(
            input_size=1,
            hidden_size=hidden_size,
            num_layers=1,
            batch_first=True,
        )
        self.embedding = nn.Embedding(n_ingredients, embed_size)

        # 7 forecast days x 7 weekdays, one-hot, used only in the calendar model.
        calendar_size = horizon * 7 if use_calendar else 0
        self.head = nn.Linear(hidden_size + embed_size + calendar_size, horizon)

    def forward(self, consumption, ingredient_idx, horizon_dow=None):
        # LSTM output for every day is unused. h_n[-1] is the final hidden state.
        # h_n shape: (num_layers, batch, hidden_size) -> (batch, 64)
        _, (h_n, _) = self.lstm(consumption)
        hidden = h_n[-1]

        # (batch, 8)
        ingredient = self.embedding(ingredient_idx)

        parts = [hidden, ingredient]
        if self.use_calendar:
            if horizon_dow is None:
                raise ValueError("Calendar model requires the weekday of each forecast day.")
            # (batch, 7, 7) -> (batch, 49)
            one_hot = nn.functional.one_hot(horizon_dow.long(), num_classes=7).float()
            parts.append(one_hot.reshape(consumption.shape[0], -1))

        # Base model: (batch, 72). Calendar model: (batch, 121).
        combined = torch.cat(parts, dim=1)
        return self.head(combined)
