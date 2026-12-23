"""V6 LSTM-only forecasting architectures.

Families (every sequence encoder/decoder is an LSTM; no trees/Transformers/GRU):
  lstm         : LSTM encoder -> last hidden + context + flattened future -> MLP
  stacked      : >=2-layer LSTM encoder with inter-layer dropout -> MLP
  residual     : LSTM predicts a delta on the causal same-weekday baseline
  encdec       : LSTM encoder -> LSTM decoder over the 7 horizon steps
  attn         : LSTM encoder + per-horizon attention pooling over history
  multiscale   : short-window LSTM + full-window LSTM branches -> MLP
  multivariate : product-history LSTM + store-context LSTM branches -> MLP
"""
from __future__ import annotations

import torch
import torch.nn as nn

HORIZON = 7
FAMILIES = ("lstm", "stacked", "residual", "encdec", "attn", "multiscale", "multivariate")


def _act(name: str):
    if name == "gelu":
        return nn.GELU()
    if name == "silu":
        return nn.SiLU()
    if name == "tanh":
        return nn.Tanh()
    return nn.ReLU()


def _mlp(in_dim: int, hidden: int, out_dim: int, dropout: float = 0.0,
         layers: int = 1, activation: str = "relu"):
    if hidden <= 0:
        return nn.Linear(in_dim, out_dim)
    mods = []
    d = in_dim
    for _ in range(max(1, int(layers))):
        mods.append(nn.Linear(d, hidden))
        mods.append(_act(activation))
        if dropout > 0:
            mods.append(nn.Dropout(dropout))
        d = hidden
    mods.append(nn.Linear(d, out_dim))
    return nn.Sequential(*mods)


def _resolve_store_idx(cfg: dict, in_channels: int) -> list[int]:
    if cfg.get("store_channel_indices"):
        idx = [int(i) for i in cfg["store_channel_indices"] if 0 <= int(i) < in_channels]
        if idx:
            return idx
    ch_names = cfg.get("channel_names") or []
    wanted = cfg.get("store_seq_channels") or [
        "store_total_z", "store_customer_z", "weekday_sin", "weekday_cos",
        "month_sin", "month_cos", "year_lin", "closed_fixed_hist",
    ]
    pos = {c: i for i, c in enumerate(ch_names)}
    idx = [pos[c] for c in wanted if c in pos]
    if idx:
        return idx
    return list(range(min(6, in_channels)))


class V6LSTM(nn.Module):
    def __init__(self, n_ingredients: int, n_stores: int, in_channels: int,
                 fut_dim: int, family: str = "lstm", hidden: int = 96,
                 layers: int = 1, embed_ing: int = 12, embed_store: int = 8,
                 use_store_embed: bool = True, use_level: bool = True,
                 dropout: float = 0.0, head_hidden: int = 64,
                 head_dropout: float = 0.1, head_layers: int = 1,
                 attn_dim: int = 48, short_window: int = 7,
                 activation: str = "relu", horizon: int = HORIZON,
                 level_dim: int = 13, store_channel_indices: list[int] | None = None):
        super().__init__()
        if family not in FAMILIES:
            raise ValueError(f"unknown family {family}")
        self.family = family
        self.n_ingredients = n_ingredients
        self.n_stores = n_stores
        self.in_channels = in_channels
        self.fut_dim = fut_dim
        self.hidden = int(hidden)
        self.horizon = int(horizon)
        if family == "stacked":
            layers = max(2, int(layers))
        self.num_layers = int(layers)
        self.use_ing_embed = int(embed_ing) > 0
        self.embed_ing = nn.Embedding(n_ingredients, int(embed_ing)) if self.use_ing_embed else None
        self.use_store_embed = bool(use_store_embed) and int(embed_store) > 0
        self.embed_store = nn.Embedding(n_stores, int(embed_store)) if self.use_store_embed else None
        self.use_level = bool(use_level)
        ctx_dim = ((int(embed_ing) if self.use_ing_embed else 0) +
                   (int(embed_store) if self.use_store_embed else 0) +
                   (int(level_dim) if self.use_level else 0))
        self.ctx_dim = ctx_dim
        self.head_layers = int(head_layers)
        self.activation = activation
        self.dropout = float(dropout)
        lstm_dropout = self.dropout if self.num_layers > 1 else 0.0

        if family == "encdec":
            self.encoder = nn.LSTM(in_channels, self.hidden, num_layers=self.num_layers,
                                   batch_first=True, dropout=lstm_dropout)
            dec_in = fut_dim + ctx_dim + self.horizon
            self.decoder = nn.LSTM(dec_in, self.hidden, num_layers=1, batch_first=True)
            self.head = _mlp(self.hidden + ctx_dim + fut_dim + self.horizon,
                             head_hidden, 1, head_dropout, head_layers, activation)
        elif family == "attn":
            self.encoder = nn.LSTM(in_channels, self.hidden, num_layers=self.num_layers,
                                   batch_first=True, dropout=lstm_dropout)
            self.attn_q = nn.Linear(ctx_dim + fut_dim + self.horizon, attn_dim)
            self.attn_k = nn.Linear(self.hidden, attn_dim)
            self.attn_v = nn.Linear(self.hidden, self.hidden)
            self.head = _mlp(self.hidden + ctx_dim + fut_dim + self.horizon,
                             head_hidden, 1, head_dropout, head_layers, activation)
        elif family == "multiscale":
            self.short_window = int(short_window)
            self.long_encoder = nn.LSTM(in_channels, self.hidden, num_layers=self.num_layers,
                                        batch_first=True, dropout=lstm_dropout)
            self.short_encoder = nn.LSTM(in_channels, self.hidden, num_layers=1,
                                         batch_first=True)
            self.drop = nn.Dropout(self.dropout) if self.dropout > 0 else nn.Identity()
            self.head = _mlp(2 * self.hidden + ctx_dim + self.horizon * fut_dim,
                             head_hidden, self.horizon, head_dropout, head_layers, activation)
        elif family == "multivariate":
            self.store_idx = _resolve_store_idx({"store_channel_indices": store_channel_indices},
                                                in_channels)
            self.own_encoder = nn.LSTM(in_channels, self.hidden, num_layers=self.num_layers,
                                       batch_first=True, dropout=lstm_dropout)
            self.store_encoder = nn.LSTM(len(self.store_idx), self.hidden, num_layers=1,
                                         batch_first=True)
            self.drop = nn.Dropout(self.dropout) if self.dropout > 0 else nn.Identity()
            self.head = _mlp(2 * self.hidden + ctx_dim + self.horizon * fut_dim,
                             head_hidden, self.horizon, head_dropout, head_layers, activation)
        else:
            self.encoder = nn.LSTM(in_channels, self.hidden, num_layers=self.num_layers,
                                   batch_first=True, dropout=lstm_dropout)
            self.drop = nn.Dropout(self.dropout) if self.dropout > 0 else nn.Identity()
            self.head = _mlp(self.hidden + ctx_dim + self.horizon * fut_dim,
                             head_hidden, self.horizon, head_dropout, head_layers, activation)

    def _ctx(self, idx, store, level):
        parts = []
        if self.use_ing_embed:
            parts.append(self.embed_ing(idx))
        if self.use_store_embed:
            parts.append(self.embed_store(store))
        if self.use_level:
            parts.append(level)
        if not parts:
            return level.new_zeros((level.shape[0], 0))
        return torch.cat(parts, dim=1)

    def forward(self, x, idx, store, level, fut, base=None):
        B = x.shape[0]
        ctx = self._ctx(idx, store, level)
        hpos = torch.eye(self.horizon, device=x.device, dtype=x.dtype).unsqueeze(0).expand(B, -1, -1)

        if self.family == "encdec":
            _, (h_n, c_n) = self.encoder(x)
            h0 = h_n[-1:].contiguous()
            c0 = c_n[-1:].contiguous()
            ctx_seq = ctx.unsqueeze(1).expand(-1, self.horizon, -1)
            dec_in = torch.cat([fut, ctx_seq, hpos], dim=-1)
            out, _ = self.decoder(dec_in, (h0, c0))
            feats = torch.cat([out, ctx_seq, fut, hpos], dim=-1)
            return self.head(feats).squeeze(-1)

        if self.family == "attn":
            enc_out, _ = self.encoder(x)
            keys = self.attn_k(enc_out)
            vals = self.attn_v(enc_out)
            ctx_h = ctx.unsqueeze(1).expand(-1, self.horizon, -1)
            q_in = torch.cat([ctx_h, fut, hpos], dim=-1)
            q = self.attn_q(q_in)
            scores = torch.einsum("bha,bla->bhl", q, keys) / (q.shape[-1] ** 0.5)
            w = torch.softmax(scores, dim=-1)
            read = torch.einsum("bhl,blv->bhv", w, vals)
            feats = torch.cat([read, ctx_h, fut, hpos], dim=-1)
            return self.head(feats).squeeze(-1)

        if self.family == "multiscale":
            _, (hl, _) = self.long_encoder(x)
            sw = min(int(self.short_window), x.shape[1])
            _, (hs, _) = self.short_encoder(x[:, -sw:, :])
            h = torch.cat([hl[-1], hs[-1]], dim=1)
            h = self.drop(h)
            feats = torch.cat([h, ctx, fut.reshape(B, self.horizon * self.fut_dim)], dim=1)
            return self.head(feats)

        if self.family == "multivariate":
            _, (ho, _) = self.own_encoder(x)
            xs = x[:, :, self.store_idx]
            _, (hs, _) = self.store_encoder(xs)
            h = torch.cat([ho[-1], hs[-1]], dim=1)
            h = self.drop(h)
            feats = torch.cat([h, ctx, fut.reshape(B, self.horizon * self.fut_dim)], dim=1)
            return self.head(feats)

        _, (h_n, _) = self.encoder(x)
        h = self.drop(h_n[-1])
        feats = torch.cat([h, ctx, fut.reshape(B, self.horizon * self.fut_dim)], dim=1)
        out = self.head(feats)
        if self.family == "residual":
            if base is None:
                raise ValueError("residual family requires base_z")
            out = base + out
        return out


def build_model(cfg: dict, n_ingredients: int, n_stores: int,
                in_channels: int, fut_dim: int, level_dim: int = 13) -> V6LSTM:
    if cfg.get("family", "lstm") == "multivariate":
        resolved = _resolve_store_idx(cfg, in_channels)
        cfg["store_channel_indices"] = resolved
    return V6LSTM(
        n_ingredients=n_ingredients, n_stores=n_stores,
        in_channels=in_channels, fut_dim=fut_dim,
        family=cfg.get("family", "lstm"),
        hidden=int(cfg.get("hidden", 96)),
        layers=int(cfg.get("layers", 1)),
        embed_ing=int(cfg.get("embed_ing", 12)),
        embed_store=int(cfg.get("embed_store", 8)),
        use_store_embed=bool(cfg.get("use_store_embed", True)),
        use_level=bool(cfg.get("use_level", True)),
        dropout=float(cfg.get("dropout", 0.0)),
        head_hidden=int(cfg.get("head_hidden", 64)),
        head_dropout=float(cfg.get("head_dropout", 0.1)),
        head_layers=int(cfg.get("head_layers", 1)),
        attn_dim=int(cfg.get("attn_dim", 48)),
        short_window=int(cfg.get("short_window", 7)),
        activation=str(cfg.get("activation", "relu")),
        horizon=int(cfg.get("horizon", HORIZON)),
        level_dim=int(cfg.get("level_dim", level_dim)),
        store_channel_indices=cfg.get("store_channel_indices"),
    )


def n_params(model: nn.Module) -> int:
    return sum(p.numel() for p in model.parameters() if p.requires_grad)
