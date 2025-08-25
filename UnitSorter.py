import simpy
import random
import numpy as np
from itertools import repeat
from Resources import MyResourcePool
from math import ceil

#%%
class ChuteCapacityError(Exception):
    pass
#%%
class Parameters():

    class InductionPrams():
        
        def __init__(self):
            
            self.min_ic = 16
            self.mode_ic = 17
            self.max_ic = 20
            self.min_clam = 3
            self.mode_clam = 4
            self.max_clam = 4.5
            self.induct_op_num = 12
 
    class ChuteParams():
        
        def __init__(self):
            
            self.min_chute = 10
            self.mode_chute = 11
            self.max_chute = 13
            self.emptying_threshold = 1
            self.num_chutes = 300
            self.chute_cap = 240
            self.chute_op_num = 15
            self.xtra_chute_op = 0

    class BeltPrams():
        
        def __init__(self):
            
            self.nearside_zone1_min = 47
            self.nearside_zone1_mode = 101
            self.nearside_zone1_max = 155
            self.nearside_zone2_min = 89.5
            self.nearside_zone2_mode = 123
            self.nearside_zone2_max = 197
            self.nearside_zone3_min = 132
            self.nearside_zone3_mode = 186
            self.nearside_zone3_max = 250
            self.nearside_zone4_min = 337
            self.nearside_zone4_mode = 391
            self.nearside_zone4_max = 444
            self.nearside_zone5_min = 378
            self.nearside_zone5_mode = 432
            self.nearside_zone5_max = 487
            self.nearside_zone6_min = 420
            self.nearside_zone6_mode = 475
            self.nearside_zone6_max = 531

            self.farside_zone4_min = 28
            self.farside_zone4_mode = 91
            self.farside_zone4_max = 126
            self.farside_zone5_min = 70
            self.farside_zone5_mode = 120
            self.farside_zone5_max = 169
            self.farside_zone6_min = 113
            self.farside_zone6_mode = 162
            self.farside_zone6_max = 211
            self.farside_zone1_min = 286
            self.farside_zone1_mode = 356
            self.farside_zone1_max = 427
            self.farside_zone2_min = 328
            self.farside_zone2_mode = 420
            self.farside_zone2_max =  469
            self.farside_zone3_min = 372
            self.farside_zone3_mode = 442
            self.farside_zone3_max = 520

            self.belt_speed = 2.695
            self.belt_cap = 385
     
#%%
class InductionStation():
    
    def __init__(self, env, wave):
        
        self.env = env
        self.wave = wave
        self.induct_prams = Parameters.InductionPrams()
        self.induct_op = MyResourcePool(self.env, self.induct_prams.induct_op_num)
        self.induction_done = 0
        self.machine = simpy.Container(self.env, init = 0, capacity = 1)

    def set_induct_op_num(self, op_num):
        self.induct_op = MyResourcePool(self.env, op_num)

    def ic_scan_time(self):
        
        return np.random.triangular(self.induct_prams.min_ic,self.induct_prams.mode_ic,
                                    self.induct_prams.max_ic)
    
    def ic_scan_activity(self, clamshell, resource):

        # self.wave.loc[self.wave['parent_hu_id'] == 
        #               self.wave.loc[clamshell,'parent_hu_id'], 'Scanned'] = True                
        self.wave.loc[self.wave['parent_hu_id'] == 
                      self.wave.loc[clamshell,'parent_hu_id'], 'IC_scan_done'] = self.env.now
        self.wave.loc[self.wave['parent_hu_id'] == 
                      self.wave.loc[clamshell,'parent_hu_id'], 'Clam_scan_queue'] = self.env.now
        self.wave.loc[self.wave['parent_hu_id'] == 
                      self.wave.loc[clamshell,'parent_hu_id'], 'Induct_op_IC'] = resource.id
    
    def ic_scan(self, ic):

        # self.wave.loc[self.wave['parent_hu_id'] == 
        #               self.wave.loc[clamshell,'parent_hu_id'], 'Scanned'] = True                
        self.wave.loc[self.wave['parent_hu_id'] == 
                      ic, 'IC_scan_done'] = self.env.now
        self.wave.loc[self.wave['parent_hu_id'] == 
                      ic, 'Clam_scan_queue'] = self.env.now



    def clam_scan_time(self):
        
        return np.random.triangular(self.induct_prams.min_clam, self.induct_prams.mode_clam,
                                    self.induct_prams.max_clam)
    
    def clam_scan_activity(self, clamshell, resource):
        self.wave.loc[clamshell,'Clam_scan_done']= self.env.now
        self.wave.loc[clamshell, 'Induct_op_Clam'] = resource.id
        self.induction_done +=1
    
#%%
class ChuteStation:
    
    def __init__(self, env, wave):
        # CR: chute_params should be in the field
        self.env = env
        self.wave = wave
        self.chute_prams = Parameters.ChuteParams()
        self.all_chutes = self.initialize_all_chutes()
        self.chutes_needed = list(set(self.wave['Assigned_chute']))
        self.chutes_needed_num = len(self.chutes_needed)
        self.chutes = {}
        self.chute_zone = {}
        self.chutes_status = {}
        self.chute_items = {}
        self.chutes_level_down = {}
        self.chutes_level_up = {}
        self.chute_op = MyResourcePool(self.env, self.chute_prams.chute_op_num)
        
        self.initialize_chutes()
        self.initialize_chute_status()
        self.initialize_chute_levels(self.wave)
    
    def set_chute_op_num(self, op_num):
        self.chute_op = MyResourcePool(self.env, op_num)

    def initialize_all_chutes(self):
        
        all_chutes = {}
        for chute_id in range(1, self.chute_prams.num_chutes+1):
            all_chutes[chute_id] = simpy.Container(self.env, capacity = self.chute_prams.chute_cap, init = 0)
        return all_chutes

    def initialize_chutes(self):
        
        chutes = {key: self.all_chutes[key] for key in list(self.all_chutes)[:self.chutes_needed_num]}
        self.chutes = {key: value for key, value in zip(self.chutes_needed, chutes.values())}

        zone_sizes = [41, 41, 42, 41, 41, 42]
        key_counter = 1
        for zone, zone_size in enumerate(zone_sizes, start=1):
            for _ in range(zone_size):
                self.chute_zone[key_counter] = zone
                key_counter += 1
        self.chute_zone = {key: value for key, value in zip(self.chutes_needed, self.chute_zone.values())}

    def initialize_chute_status(self):
        
        for chute_id, _ in self.chutes.items():
            self.chutes_status[chute_id] = False
            self.chute_items[chute_id] = []

    def initialize_chute_levels(self, wave):
        
        self.chutes_level_down = dict(zip(wave['Assigned_chute'], wave['Chute_quantity']))
        self.chutes_level_up = dict(zip(self.chutes_needed, repeat(0)))
                   
    def get_chute_attributes(self):
        
        return self.chutes, self.chutes_status, self.chute_items, self.chutes_level_down, self.chutes_level_up
    
    def chute_level(self, clamshell):
        
        return self.chutes[self.wave.loc[clamshell,'Assigned_chute']].level
        
    def is_full(self, clamshell):

        if self.chutes[self.wave.loc[clamshell,'Assigned_chute']].level > self.chute_prams.chute_cap:

            raise ChuteCapacityError(f"Chute for order {self.wave.loc[clamshell,'Assigned_chute']} has exceeded the chute capacity. There are {self.chutes[self.wave.loc[clamshell,'Assigned_chute']].level} clamshells in the chute")
    
    def chute_adding(self, clamshell):
        
        return self.chutes[self.wave.loc[clamshell,'Assigned_chute']].put(1)

    def chute_adding_activity(self, clamshell):
        
        self.chutes_level_up[self.wave.loc[clamshell,'Assigned_chute']] +=1
        self.chute_items[self.wave.loc[clamshell,'Assigned_chute']].append(self.wave.loc[clamshell,'SortationLinkId'])
    
    def chute_emptying(self, clamshell, qnty = None):
        
        if qnty is None:
            
            q = self.chute_prams.chute_cap
        else:
            q = qnty
        
        return self.chutes[self.wave.loc[clamshell,'Assigned_chute']].get(q)  

    def chute_emptying_begin(self):
        
        return self.env.now  
    
    def chute_emptying_time(self):
        
        return np.random.triangular(self.chute_prams.min_chute, self.chute_prams.mode_chute, self.chute_prams.max_chute)
    
    def chute_emptying_condition(self, clamshell):
        
        return self.chutes[self.wave.loc[clamshell,'Assigned_chute']].level == self.chute_prams.chute_cap and self.chutes_status[self.wave.loc[clamshell,'Assigned_chute']] is False
    
    def chute_emptying_activity(self, clamshell, begin, qnty = None):
        
        if qnty is None:
            
            q = self.chute_prams.chute_cap
        else:
            q = qnty
        
        self.chutes_level_down[self.wave.loc[clamshell,'Assigned_chute']] -= q
        removed_item = random.sample(self.chute_items[self.wave.loc[clamshell,'Assigned_chute']], q)
        self.chute_items[self.wave.loc[clamshell,'Assigned_chute']] = [item for item in self.chute_items[self.wave.loc[clamshell,'Assigned_chute']] if item not in removed_item]
        self.wave.loc[self.wave['SortationLinkId'].isin(removed_item), 'Clam_chute_remove_start'] = begin
        self.wave.loc[self.wave['SortationLinkId'].isin(removed_item), 'Clam_chute_remove'] = self.env.now

    
    def chute_emptying_all(self, c, q):
        
        return self.chutes[c].get(q) 

    def chute_emptying_activity_all(self, c, begin, q):
        
        self.chutes_level_down[c] -= q
        # removed_item = random.sample(self.chute_items[c], q)
        removed_item = self.chute_items[c]
        self.chute_items[c] = []
        self.wave.loc[self.wave['SortationLinkId'].isin(removed_item), 'Clam_chute_remove_start'] = begin
        self.wave.loc[self.wave['SortationLinkId'].isin(removed_item), 'Clam_chute_remove'] = self.env.now

#%%
class ConveyorBelt():
    
    def __init__(self, env):
        
        self.env = env
        self.belt_prams = Parameters.BeltPrams()
        self.belt = simpy.Container(self.env, init = 0, capacity = self.belt_prams.belt_cap)
        self.induction_done = 0

    def set_belt_cap(self, cap):
        self.belt = simpy.Container(self.env, init = 0, capacity = cap)
   
    def is_full(self):
        
        return self.belt.level >= self.belt.capacity
    
    def add_clam(self):

        return self.belt.put(1)
    
    def remove_clam(self):

        self.induction_done +=1
        return self.belt.get(1)
    
    def belt_travel_time(self, induct_op, zone, op):
        
        if op in range(1, ceil(induct_op/2) + 1):
            side = 'nearside'
        elif op in range(ceil(induct_op/2) + 1, induct_op + 1):
            side = 'farside'
        else:
            raise ValueError("Invalid operation")

        # if op in range(1, 11):
        #     side = 'nearside'
        # elif op in range(11, induct_op + 21):
        #     side = 'farside'
        # else:
        #     raise ValueError("Invalid operation")

        param_prefix = f"{side}_zone{zone}"
        min_value = getattr(self.belt_prams, f"{param_prefix}_min")
        mode_value = getattr(self.belt_prams, f"{param_prefix}_mode")
        max_value = getattr(self.belt_prams, f"{param_prefix}_max")
        return (np.random.triangular(min_value, mode_value, max_value)) / self.belt_prams.belt_speed
    
    
    def level(self):
        
        print(f"Conveyor Belt level is {self.belt.level}")

