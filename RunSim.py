from SortationSimulation import Simulation
import pandas as pd
from SimulationStats import Stats

wave = pd.read_csv("InputExample.csv")

sim = Simulation(wave)
sim.run_simulation()

for order, chute in sim.chute_station.chutes.items():
            if chute.level != 0:
                print(chute.level)
# stats = Stats(sim)
# stats.get_stats()
