"""Tabular Q-learning policy simulator for exercise 11."""

from __future__ import annotations

import importlib

import numpy as np
import pandas as pd
import gymnasium as gym
from gymnasium import spaces

from .constants import PRODUCTION_COEFFICIENTS


ACTION_NAMES = {
    0: "Truyền thống",
    1: "Cân bằng",
    2: "Số hóa nhanh",
    3: "AI dẫn dắt",
    4: "Bao trùm",
}

ACTION_ALLOCATIONS = {
    0: np.array([0.70, 0.10, 0.10, 0.10], dtype=float),
    1: np.array([0.40, 0.25, 0.15, 0.20], dtype=float),
    2: np.array([0.25, 0.45, 0.15, 0.15], dtype=float),
    3: np.array([0.20, 0.20, 0.45, 0.15], dtype=float),
    4: np.array([0.30, 0.20, 0.10, 0.40], dtype=float),
}

STATE_LABELS = {
    "gdp_growth": ["thấp", "trung bình", "cao"],
    "digital": ["thấp", "trung bình", "cao"],
    "ai_capacity": ["thấp", "trung bình", "cao"],
    "unemployment_risk": ["thấp", "trung bình", "cao"],
}

BASE_2025 = {
    "Y": 12847.6,
    "K": 25900.0,
    "L": 53.4,
    "D": 19.5,
    "AI": 80.1,
    "H": 29.2,
}


def _calibrated_tfp() -> float:
    c = PRODUCTION_COEFFICIENTS
    return float(
        BASE_2025["Y"]
        / (
            BASE_2025["K"] ** c["K"]
            * BASE_2025["L"] ** c["L"]
            * BASE_2025["D"] ** c["D"]
            * BASE_2025["AI"] ** c["AI"]
            * BASE_2025["H"] ** c["H"]
        )
    )


def _production(A: float, K: float, L: float, D: float, AI: float, H: float) -> float:
    c = PRODUCTION_COEFFICIENTS
    return float(A * K ** c["K"] * L ** c["L"] * D ** c["D"] * AI ** c["AI"] * H ** c["H"])


def _bucket(value: float, thresholds: tuple[float, float]) -> int:
    if value < thresholds[0]:
        return 0
    if value < thresholds[1]:
        return 1
    return 2


class VietnamEconomyEnv(gym.Env):
    """Gymnasium MDP with 81 discrete states and 5 policy actions."""

    metadata = {"render_modes": []}

    def __init__(self, seed: int = 42):
        super().__init__()
        self.action_space = spaces.Discrete(5)
        self.observation_space = spaces.MultiDiscrete([3, 3, 3, 3])
        self.rng = np.random.default_rng(seed)
        self.t = 0
        self.T = 10
        self.A0 = _calibrated_tfp()
        self.reward_weights = np.array([0.40, 0.25, 0.20, 0.15], dtype=float)
        self.risk_index_scale = 34.0
        self.state = np.array([1, 1, 0, 1], dtype=int)
        self.K = 27500.0
        self.L = 54.0
        self.D = 20.3
        self.AI = 86.0
        self.H = 30.0
        self.A = self.A0 * 1.012
        self.Y = _production(self.A, self.K, self.L, self.D, self.AI, self.H)
        self.unemployment_risk = 1.35

    def reset(self, seed: int | None = None, options: dict | None = None) -> tuple[np.ndarray, dict]:
        super().reset(seed=seed)
        state = (options or {}).get("state", (1, 1, 0, 1))
        self.t = 0
        self.K = 27500.0
        self.L = 54.0
        self.D = 16.0 + 7.0 * float(state[1])
        self.AI = 72.0 + 34.0 * float(state[2])
        self.H = 26.0 + 4.5 * (2.0 - max(0.0, float(state[3]) - 1.0))
        self.A = self.A0 * 1.012
        self.Y = _production(self.A, self.K, self.L, self.D, self.AI, self.H)
        self.unemployment_risk = 0.45 + 0.72 * float(state[3])
        self.state = np.array(
            [
                int(state[0]),
                _bucket(self.D, (20.0, 30.0)),
                _bucket(self.AI, (95.0, 135.0)),
                _bucket(self.unemployment_risk, (0.95, 1.65)),
            ],
            dtype=int,
        )
        return self.state.copy(), {}

    def step(self, action: int) -> tuple[np.ndarray, float, bool, bool, dict]:
        alloc = ACTION_ALLOCATIONS[action]
        prev_y = self.Y
        prev_unemployment = self.unemployment_risk
        budget = 1000.0
        self.K += alloc[0] * budget
        self.D += alloc[1] * budget / 100.0
        self.AI += alloc[2] * budget / 20.0
        self.H += alloc[3] * budget / 200.0
        self.L *= 1.006
        self.Y = _production(self.A, self.K, self.L, self.D, self.AI, self.H)

        delta_gdp = (self.Y / max(prev_y, 1e-9) - 1.0) * 100.0
        ai_pressure = 0.52 * alloc[2] + 0.08 * self.state[2]
        retraining_relief = 0.70 * alloc[3] + 0.08 * delta_gdp
        self.unemployment_risk = float(np.clip(prev_unemployment + ai_pressure - retraining_relief, 0.0, 2.9))
        unemployment_change = self.unemployment_risk - prev_unemployment
        cyber_risk = self.risk_index_scale * max(0.0, 1.15 * alloc[2] + 0.18 * alloc[1] - 0.45 * alloc[3])
        emission = self.risk_index_scale * max(0.0, 0.70 * alloc[0] + 0.85 * alloc[2] - 0.20 * alloc[1])
        reward_terms = np.array([delta_gdp, unemployment_change, cyber_risk, emission], dtype=float)
        reward = float(self.reward_weights @ np.array([reward_terms[0], -reward_terms[1], -reward_terms[2], -reward_terms[3]]))

        self.state = np.array(
            [
                _bucket(delta_gdp / 100.0, (0.035, 0.065)),
                _bucket(self.D, (20.0, 30.0)),
                _bucket(self.AI, (95.0, 135.0)),
                _bucket(self.unemployment_risk, (0.95, 1.65)),
            ],
            dtype=int,
        )
        self.t += 1
        terminated = self.t >= self.T
        info = {
            "Y": self.Y,
            "delta_gdp": delta_gdp,
            "K": self.K,
            "D": self.D,
            "AI": self.AI,
            "H": self.H,
            "unemployment_change": unemployment_change,
            "cyber_risk": cyber_risk,
            "emission": emission,
            "reward": reward,
        }
        return self.state.copy(), float(reward), terminated, False, info


class SimpleVietnamEconomyEnv(VietnamEconomyEnv):
    """Backward-compatible wrapper returning the old 3-value API."""

    def reset_simple(self, state: tuple[int, int, int, int] = (1, 1, 0, 1)) -> np.ndarray:
        obs, _ = super().reset(options={"state": state})
        return obs

    def step_simple(self, action: int) -> tuple[np.ndarray, float, bool]:
        obs, reward, terminated, truncated, _ = super().step(action)
        return obs, reward, terminated or truncated


def train_q_learning(
    episodes: int = 10000,
    learning_rate: float = 0.10,
    discount: float = 0.95,
    seed: int = 42,
    epsilon_decay_episodes: int = 10000,
) -> tuple[np.ndarray, pd.DataFrame]:
    """Train tabular Q-learning and return Q table plus learning curve."""

    rng = np.random.default_rng(seed)
    env = VietnamEconomyEnv(seed=seed)
    q = np.zeros((3, 3, 3, 3, 5), dtype=float)
    curve = []
    for ep in range(episodes):
        state, _ = env.reset()
        total_reward = 0.0
        epsilon = max(0.05, 1.0 - 0.95 * ep / max(1, epsilon_decay_episodes - 1))
        done = False
        while not done:
            if rng.random() < epsilon:
                action = int(rng.integers(0, env.action_space.n))
            else:
                action = int(np.argmax(q[tuple(state)]))
            next_state, reward, terminated, truncated, _ = env.step(action)
            done = terminated or truncated
            old = q[tuple(state) + (action,)]
            target = reward + discount * q[tuple(next_state)].max() * (not done)
            q[tuple(state) + (action,)] = old + learning_rate * (target - old)
            total_reward += reward
            state = next_state
        curve.append({"episode": ep + 1, "total_reward": total_reward, "epsilon": epsilon})
    return q, pd.DataFrame(curve)


def policy_for_states(q: np.ndarray, states: list[tuple[int, int, int, int]] | None = None) -> pd.DataFrame:
    """Extract the best action for representative states."""

    if states is None:
        states = [
            (1, 1, 0, 1),
            (0, 0, 0, 2),
            (2, 2, 2, 0),
            (1, 2, 1, 1),
            (0, 1, 2, 2),
        ]
    rows = []
    keys = list(STATE_LABELS)
    for state in states:
        action = int(np.argmax(q[state]))
        row = {key: STATE_LABELS[key][state[i]] for i, key in enumerate(keys)}
        row.update(
            {
                "state": str(state),
                "recommended_action": action,
                "recommended_policy": ACTION_NAMES[action],
                "q_value": float(q[state + (action,)]),
            }
        )
        rows.append(row)
    return pd.DataFrame(rows)


def evaluate_fixed_policy(action: int, episodes: int = 200) -> float:
    """Evaluate a fixed action over deterministic 10-year episodes."""

    env = VietnamEconomyEnv(seed=42)
    rewards = []
    for _ in range(episodes):
        env.reset()
        total = 0.0
        done = False
        while not done:
            _, reward, terminated, truncated, _ = env.step(action)
            done = terminated or truncated
            total += reward
        rewards.append(total)
    return float(np.mean(rewards))


def evaluate_q_policy(q: np.ndarray, episodes: int = 200, seed: int = 42) -> float:
    """Evaluate the greedy policy induced by a trained Q table."""

    env = VietnamEconomyEnv(seed=seed)
    rewards = []
    for _ in range(episodes):
        state, _ = env.reset()
        total = 0.0
        done = False
        while not done:
            action = int(np.argmax(q[tuple(state)]))
            state, reward, terminated, truncated, _ = env.step(action)
            done = terminated or truncated
            total += reward
        rewards.append(total)
    return float(np.mean(rewards))


def evaluate_random_policy(episodes: int = 200, seed: int = 42) -> float:
    """Evaluate a uniformly random rule-based policy."""

    rng = np.random.default_rng(seed)
    env = VietnamEconomyEnv(seed=seed)
    rewards = []
    for _ in range(episodes):
        env.reset()
        total = 0.0
        done = False
        while not done:
            _, reward, terminated, truncated, _ = env.step(int(rng.integers(0, 5)))
            done = terminated or truncated
            total += reward
        rewards.append(total)
    return float(np.mean(rewards))


def _ensure_importlib_metadata() -> None:
    """Load importlib.metadata for optional libraries that access it lazily."""

    if hasattr(importlib, "metadata"):
        return
    try:
        import importlib.metadata as metadata_module
    except Exception:
        try:
            import importlib_metadata as metadata_module  # type: ignore[import-not-found]
        except Exception:
            return
    setattr(importlib, "metadata", metadata_module)


def dqn_extension_baseline(total_timesteps: int = 1500, seed: int = 42) -> dict[str, float | bool | str | None]:
    """Optional exercise 11.3.5 DQN baseline with two 64-unit hidden layers.

    The function is intentionally optional: if stable-baselines3 or torch is
    not installed, the dashboard reports that the DQN extension is unavailable
    instead of failing the core assignment.
    """

    _ensure_importlib_metadata()
    try:
        from stable_baselines3 import DQN
    except Exception as exc:
        return {"available": False, "status": f"stable-baselines3 unavailable: {exc}", "mean_reward": None}

    env = VietnamEconomyEnv(seed=seed)
    model = DQN(
        "MlpPolicy",
        env,
        policy_kwargs={"net_arch": [64, 64]},
        learning_rate=1e-3,
        gamma=0.95,
        exploration_fraction=0.35,
        exploration_final_eps=0.05,
        seed=seed,
        verbose=0,
    )
    model.learn(total_timesteps=total_timesteps)
    rewards = []
    for _ in range(50):
        obs, _ = env.reset()
        total = 0.0
        done = False
        while not done:
            action, _ = model.predict(obs, deterministic=True)
            obs, reward, terminated, truncated, _ = env.step(int(action))
            done = terminated or truncated
            total += reward
        rewards.append(total)
    return {"available": True, "status": "DQN trained with net_arch=[64,64]", "mean_reward": float(np.mean(rewards))}
