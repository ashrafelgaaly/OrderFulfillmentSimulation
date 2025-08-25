import simpy
import pandas as pd
from UnitSorter import InductionStation, ConveyorBelt, ChuteStation

#%%
class Simulation():
    
    def __init__(self, wave, strat = 2):
        
        self.env = simpy.Environment()
        self.wave = wave
        self.strat = strat
        self.initialize_wave()
        
        # self.wave = self.wave.sort_values(by='Order_quantity', ascending=False)
        # self.sorted_containers = self.sorted_containers.reindex(list(self.wave['parent_hu_id'].drop_duplicates(keep='first')))
        # self.sorted_containers = pd.Series(self.wave['parent_hu_id'].drop_duplicates(keep='first'), index=self.wave['parent_hu_id'])

        self.induct_station = InductionStation(self.env, self.wave)
        self.chute_station = ChuteStation(self.env, self.wave)
        self.belt = ConveyorBelt(self.env)

        self.cap_indicator = [0] * self.induct_station.induct_prams.induct_op_num

    def wave_sort(self, wave):

        remaining_ic = wave.copy()
        sorted_wave = pd.DataFrame(columns=wave.columns)

        while len(sorted_wave) != len(wave):
            remaining_ic = remaining_ic.sort_values(by='Order_quantity', ascending=False)
            remaining_ic = remaining_ic.reset_index(drop=True)
            largest_order_id = remaining_ic['TargetSortPointId'].iloc[0]
            similar_ic = remaining_ic[remaining_ic['parent_hu_id'].isin(remaining_ic[remaining_ic['TargetSortPointId'] == largest_order_id]['parent_hu_id'])]
            similar_ic = pd.concat([similar_ic[similar_ic['TargetSortPointId'] == largest_order_id],\
                                    similar_ic[similar_ic['TargetSortPointId'] != largest_order_id]])

            remaining_ic = pd.concat([remaining_ic, similar_ic]).drop_duplicates(keep=False, ignore_index=True)
            bool_columns = ['Assigned', 'Scanned']
            similar_ic[bool_columns] = similar_ic[bool_columns].astype(bool)
            sorted_wave[bool_columns] = sorted_wave[bool_columns].astype(bool)
            sorted_wave = pd.concat([sorted_wave, similar_ic], ignore_index=True)

        return sorted_wave
    
    def initialize_wave(self):
         
        if self.strat in [0, 'greedy']:
            self.wave = self.wave_sort(self.wave)
            self.intermediate_containers = self.wave.groupby('parent_hu_id')
            self.sorted_containers = self.intermediate_containers.size()
            self.sorted_containers = self.sorted_containers.reindex(list(self.wave['parent_hu_id'].drop_duplicates(keep='first')))

        elif self.strat in [1, 'ic']:
            self.intermediate_containers = self.wave.groupby('parent_hu_id')
            self.sorted_containers = self.intermediate_containers.size().sort_values(ascending = False)

        elif self.strat in [2, 'random']:
            
            self.intermediate_containers = self.wave.groupby('parent_hu_id')
            self.sorted_containers = self.intermediate_containers.size()
        else:
            raise ValueError('Invalid IC Sorting Condition. Valid options: 0/largest, 1/smallest, 2/random')
        
    # def sorter_param_set(self, induct_op_num, chute_op_num, belt_capacity):
    #      self.induct_station.induct_op = induct_op_num
    #      self.chute_station.chute_op = chute_op_num
    #      self.belt.b

    def arrival_activity(self):

        print(f"Wave {self.wave['WaveId'][0]} simulation has started")

        for label, _ in self.sorted_containers.items():
                ic = self.intermediate_containers.get_group(label)
        
                induction = self.induction_activity(ic)
                self.env.process(induction)          
    
    def induction_activity(self, ic):

        induct_req = self.induct_station.induct_op.request()
        induct_res = yield induct_req
            
        scanning = self.scanning_activity(ic, induct_res)
        yield self.env.process(scanning)
            
    def scanning_activity(self, ic, induct_res):
        
        for clamshell, _ in ic.iterrows():
        
                if not self.wave.loc[clamshell,'Scanned']:
                    self.wave.loc[self.wave['parent_hu_id'] == 
                    self.wave.loc[clamshell,'parent_hu_id'], 'Scanned'] = True
                    self.wave.loc[self.wave['parent_hu_id'] == self.wave.loc[clamshell,'parent_hu_id'], 'IC_scan_start'] = self.env.now
                    yield self.env.timeout(self.induct_station.ic_scan_time())
                    self.induct_station.ic_scan_activity(clamshell, induct_res)
                    
                self.wave.loc[clamshell,'Clam_scan_start']= self.env.now
                yield self.env.timeout(self.induct_station.clam_scan_time())
                self.induct_station.clam_scan_activity(clamshell, induct_res)
                
                self.wave.loc[clamshell,'Clam_chute_enter']= self.env.now 
                yield self.chute_station.chute_adding(clamshell)
                self.chute_station.chute_adding_activity(clamshell)
                
                if self.chute_station.chute_emptying_condition(clamshell):
                # if self.chute_station.chute_level(clamshell) == 30:
                    
                    chute_req = self.chute_station.chute_op.request()

                    chute_resource = yield chute_req

                    emptying_begin = self.chute_station.chute_emptying_begin()

                    yield self.chute_station.chute_emptying(clamshell)
                    yield self.env.timeout(self.chute_station.chute_emptying_time())
                    self.chute_station.chute_emptying_activity(clamshell, emptying_begin)
                    self.chute_station.chute_op.release(chute_resource)
                    
                self.induct_station.induct_op.release(induct_res)
     
                
    def run_simulation(self):
        
        self.arrival_activity()
        self.env.run()
