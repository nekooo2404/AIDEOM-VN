"""Tabular Q-learning policy simulator for exercise 11."""

from __future__ import annotations

import numpy as np
import pandas as pd
import gymnasium as gym
from gymnasium import spaces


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
        self.values = np.zeros(4)
        self.state = np.array([1, 1, 0, 1], dtype=int)

    def reset(self, seed: int | None = None, options: dict | None = None) -> tuple[np.ndarray, dict]:
        super().reset(seed=seed)
        state = (options or {}).get("state", (1, 1, 0, 1))
        self.t = 0
        self.state = np.array(state, dtype=int)
        self.values = np.array([1.0, float(state[1]), float(state[2]), float(state[3])], dtype=float)
        return self.state.copy(), {}

    def step(self, action: int) -> tuple[np.ndarray, float, bool, bool, dict]:
        alloc = ACTION_ALLOCATIONS[action]
        gdp_impulse = 0.55 * alloc[0] + 0.90 * alloc[1] + 1.25 * alloc[2] + 0.75 * alloc[3]
        digital_impulse = 1.20 * alloc[1] + 0.25 * alloc[3]
        ai_impulse = 1.35 * alloc[2] + 0.15 * alloc[3]
        unemployment_change = 0.55 * alloc[2] - 1.05 * alloc[3] - 0.15 * gdp_impulse
        cyber_risk = 1.15 * alloc[2] - 0.45 * alloc[3]
        emission = 0.70 * alloc[0] + 0.85 * alloc[2]

        reward = 0.40 * gdp_impulse - 0.25 * unemployment_change - 0.20 * cyber_risk - 0.15 * emission

        self.values[0] = np.clip(self.values[0] + gdp_impulse - 0.35, 0.0, 2.9)
        self.values[1] = np.clip(self.values[1] + digital_impulse - 0.25, 0.0, 2.9)
        self.values[2] = np.clip(self.values[2] + ai_impulse - 0.18, 0.0, 2.9)
        self.values[3] = np.clip(self.values[3] + unemployment_change, 0.0, 2.9)
        self.state = np.minimum(2, np.floor(self.values).astype(int))
        self.t += 1
        terminated = self.t >= self.T
        return self.state.copy(), float(reward), terminated, False, {}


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
) -> tuple[np.ndarray, pd.DataFrame]:
    """Train tabular Q-learning and return Q table plus learning curve."""

    rng = np.random.default_rng(seed)
    env = VietnamEconomyEnv(seed=seed)
    q = np.zeros((3, 3, 3, 3, 5), dtype=float)
    curve = []
    for ep in range(episodes):
        state, _ = env.reset()
        total_reward = 0.0
        epsilon = max(0.05, 1.0 - ep / max(1, episodes * 0.65))
        done = False
        while not done:
            if rng.random() < epsilon:
                action = int(env.action_space.sample())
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


def dqn_extension_baseline(total_timesteps: int = 1500, seed: int = 42) -> dict[str, float | bool | str]:
    """Optional exercise 11.3.5 DQN baseline with two 64-unit hidden layers.

    The function is intentionally optional: if stable-baselines3 or torch is
    not installed, the dashboard reports that the DQN extension is unavailable
    instead of failing the core assignment.
    """

    try:
        from stable_baselines3 import DQN
    except Exception as exc:
        return {"available": False, "status": f"stable-baselines3 unavailable: {exc}", "mean_reward": float("nan")}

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
