from spe_env.client import SpeEnv
from spe_env.models import SpeAction


def main():
    with SpeEnv(base_url="http://localhost:8000") as env:
        r0 = env.reset()
        print("reset ->", r0.observation, "reward:", r0.reward, "done:", r0.done)

        r1 = env.step(SpeAction(message="create:First Product"))
        print("step1 ->", r1.observation, "reward:", r1.reward, "done:", r1.done)

        r2 = env.step(SpeAction(message="list"))
        print("step2 ->", r2.observation, "reward:", r2.reward, "done:", r2.done)


if __name__ == "__main__":
    main()
