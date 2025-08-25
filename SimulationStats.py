
import pandas as pd
import numpy as np 
import os

class Stats():
    
    def __init__(self, sim):
        
        self.sim = sim
        self.wave = sim.wave
        self.df_induct_op = pd.DataFrame()
        self.df_chute_op = pd.DataFrame()
        self.order_stats = pd.DataFrame()
        self.ic_stats = pd.DataFrame()
        self.zones = pd.DataFrame()
        self.started_after_chute = pd.DataFrame()
        self.chute_times = pd.DataFrame()
        self.min_num_chutes = []
        self.summary = pd.DataFrame()
        self.belt_cap_indicator = pd.DataFrame()
        self.induct_op = len(self.sim.induct_station.induct_op.resources)
        self.chute_op = len(self.sim.chute_station.chute_op.resources) - self.sim.chute_station.chute_prams.xtra_chute_op
        self.emptying_threshold = self.sim.chute_station.chute_prams.emptying_threshold
        self.belt_cap = sim.belt.belt.capacity
    
        self.col = ['parent_hu_id', 'WaveId', 'SortLevel',
         'TargetSortPointId', 'SortationLinkId',
         'StationSortPointId', 'FieldSortPointId', 'TraySortPointId',
         'Assigned_chute',
         'IC_scan_start', 'IC_scan_done',
         'Clam_scan_queue', 'Clam_scan_start', 'Clam_scan_done',
         'Clam_conveyor_beginning', 'Clam_conveyor_end',
         'Clam_chute_enter', 'Clam_chute_remove_start', 'Clam_chute_remove',
         'Induct_op_IC', 'Induct_op_Clam', 'Chute_op']
        
    def chute_check(self):
        
        chute_check = 0
        for order, chute in self.sim.chute_station.chutes.items():
            if chute.level != 0:
                print(f"Wave {self.wave['WaveId'][0]} failed. Chute for order {order} has not been fully emptied and still has {chute.level} items")
                chute_check += chute.level
        if chute_check == 0:
            print(f"Wave {self.wave['WaveId'][0]} simulation is done AND all chutes have been cleared")
        else:
            print(f"Wave {self.wave['WaveId'][0]} simulation is done BUT not all chutes have been cleared. {chute_check} items still in the chutes")
    
    def chutes_packout(self):

        self.started_after_chute = self.wave[['parent_hu_id', 'Assigned_chute', 'SortationLinkId',\
               'Order_quantity', 'IC_scan_start', 'IC_scan_done', 'Clam_scan_start',
               'Clam_scan_done', 'Clam_conveyor_beginning', 'Clam_conveyor_end',
               'Clam_chute_enter', 'Clam_chute_remove']]
        
        self.started_after_chute = self.started_after_chute.groupby('Assigned_chute').agg({'Clam_chute_enter': 'min', 'Clam_chute_remove': 'max'}).reset_index()
        
        self.started_after_chute['Span'] = self.started_after_chute['Clam_chute_remove'] - self.started_after_chute['Clam_chute_enter'] 
        self.started_after_chute['Span_Minutes'] = self.started_after_chute['Span'] / 60
        self.started_after_chute['orders_started_after'] = None
        self.started_after_chute['orders_started_after_list'] = None
        
        for i, row in self.started_after_chute.iterrows():
            orders_started_after = self.started_after_chute.loc[self.started_after_chute['Clam_chute_enter'] > row['Clam_chute_remove'], 'Assigned_chute'].nunique()
            self.started_after_chute.at[i, 'orders_started_after'] = orders_started_after
            
            orders_started_after_list = self.started_after_chute.loc[self.started_after_chute['Clam_chute_enter'] > row['Clam_chute_remove'], 'Assigned_chute'].unique().tolist()
            self.started_after_chute.at[i, 'orders_started_after_list'] = orders_started_after_list

    def num_chute_used(self):

        self.chute_times = self.started_after_chute[['Assigned_chute', 'Clam_chute_enter', 'Clam_chute_remove']]
        self.chute_times = self.chute_times.sort_values('Clam_chute_enter')

        for _, row in self.chute_times.iterrows():
            if len(self.min_num_chutes) == 0:
                self.min_num_chutes.append(row['Clam_chute_remove'])

            elif row['Clam_chute_enter'] >= min(self.min_num_chutes):
                self.min_num_chutes[self.min_num_chutes.index(min(self.min_num_chutes))] = row['Clam_chute_remove']

            else:
                self.min_num_chutes.append(row['Clam_chute_remove'])

    def op_metrics(self):

        self.wave['chute_removal_duration'] = self.wave['Clam_chute_remove']-self.wave['Clam_chute_remove_start']

        self.df_induct_op = self.wave.groupby(['parent_hu_id','Induct_op_IC']).agg(
                                            earliest_start=('IC_scan_start', 'min'),
                                            Latest_end=('Clam_scan_done', 'max')
                                            ).reset_index()

        self.df_induct_op['Busy_time'] = self.df_induct_op['Latest_end'] - self.df_induct_op['earliest_start']

        self.df_induct_op = self.df_induct_op.groupby('Induct_op_IC')['Busy_time'].sum().reset_index()

        self.df_induct_op['Idle_time'] = (self.wave['Clam_scan_done'].max() - self.wave['IC_scan_start'].min()) - self.df_induct_op['Busy_time']
        self.df_induct_op['Idle_time'] = self.df_induct_op['Idle_time'].abs()
        self.df_induct_op['Utilization'] = self.df_induct_op['Busy_time'] / (self.wave['Clam_scan_done'].max() - self.wave['IC_scan_start'].min())
        self.df_induct_op['Utilization'] = self.df_induct_op['Utilization'].apply(lambda x: f"{x*100:.2f}%")

        self.df_chute_op = self.wave.groupby('Chute_op')['chute_removal_duration'].sum().reset_index().rename(columns={'chute_removal_duration': 'Busy_time'})
        self.df_chute_op['tot1'] = self.wave['Clam_chute_remove'].max() - self.wave['Clam_chute_remove_start'].min()
        self.df_chute_op['tot2'] = self.wave['Clam_chute_remove'].max() - self.wave['Clam_scan_done'].max()
        self.df_chute_op['Idle_time'] = (self.wave['Clam_chute_remove'].max() - self.wave['Clam_chute_remove_start'].min()) - self.df_chute_op['Busy_time']
        self.df_chute_op['Utilization'] = self.df_chute_op['Busy_time'] / (self.wave['Clam_chute_remove'].max() - self.wave['Clam_chute_remove_start'].min())
        self.df_chute_op['Idle_time'] = np.where(self.df_chute_op['Chute_op'] > self.chute_op, (self.wave['Clam_chute_remove'].max() - self.wave['Clam_scan_done'].max()) - self.df_chute_op['Busy_time'], self.df_chute_op['Idle_time'])
        self.df_chute_op['Idle_time'] = self.df_chute_op['Idle_time'].abs()
        self.df_chute_op['Utilization'] = np.where(self.df_chute_op['Chute_op'] > self.chute_op, self.df_chute_op['Busy_time'] / (self.wave['Clam_chute_remove'].max() - self.wave['Clam_scan_done'].max()), self.df_chute_op['Utilization'])
        self.df_chute_op['Utilization'] = self.df_chute_op['Utilization'].apply(lambda x: f"{x*100:.2f}%")
        
    def fulfill_stats(self):
        
        ic_df = self.wave[['parent_hu_id', 'IC_scan_start', 'IC_scan_done', 'Clam_scan_start', 'Clam_scan_done', 'Clam_conveyor_beginning', 'Clam_conveyor_end', 'Clam_chute_enter', 'Clam_chute_remove_start', 'Clam_chute_remove']]
        self.ic_stats = ic_df.groupby('parent_hu_id').agg(['max', 'min'])
        self.ic_stats.columns = self.ic_stats.columns.map('_'.join)
        self.ic_stats['Duration_Minutes'] = (self.ic_stats['Clam_scan_done_max'] - self.ic_stats['IC_scan_start_min'])/60
        self.ic_stats['Duration_Hr'] = self.ic_stats['Duration_Minutes']/60
        order_df = self.wave[['TargetSortPointId', 'IC_scan_start', 'IC_scan_done', 'Clam_scan_start', 'Clam_scan_done', 'Clam_conveyor_beginning', 'Clam_conveyor_end', 'Clam_chute_enter', 'Clam_chute_remove_start', 'Clam_chute_remove']]
        self.order_stats = order_df.groupby('TargetSortPointId').agg(['max', 'min'])
        self.order_stats.columns = self.order_stats.columns.map('_'.join)
        self.order_stats['Duration_Minutes'] = (self.order_stats['Clam_chute_remove_max'] - self.order_stats['IC_scan_start_min'])/60
        self.order_stats['Duration_Hr'] = self.order_stats['Duration_Minutes']/60
        
        self.summary = pd.DataFrame({
            'Parameter': ['WaveId', 'SortLevel', 'Orders', 'Clams', 'IC', 'Induction_Operators', 'Chute_Operators', 'Additional_Chute_Operators', 'Emptying_Threshold', 'Conveyor_Belt_Cap', 'Chutes', 'Possible_Chute_Used', 'Total_Induction_Time_Minute', 'Total_Chute_Time_Minute', 'Total_Wave_Time_Minute', 'Total_Induction_Idle_Time_Minute', 'Total_Chute_Idle_Time_Minute', 'Total_Belt_Capacity_Delay', 'Average_Belt_Capacity_Delay', 'Total_Delay_Percentage', 'Average_Delay_Percentage'],
            'Value': [self.wave['WaveId'][0],\
                      self.wave['SortLevel'][0],\
                      self.wave['TargetSortPointId'].nunique(),\
                      self.wave['SortationLinkId'].nunique(),\
                      self.wave['parent_hu_id'].nunique(),\
                      self.induct_op,\
                      self.chute_op,\
                      self.sim.chute_station.chute_prams.xtra_chute_op,\
                      "{:.0%}".format(self.emptying_threshold),\
                      self.belt_cap,\
                      self.wave['Assigned_chute'].nunique(),\
                      len(self.min_num_chutes),\
                      (self.wave['Clam_scan_done'].max() - self.wave['IC_scan_start'].min())/60,\
                      (self.wave['Clam_chute_remove'].max() - self.wave['Clam_chute_remove_start'].min())/60,\
                      (self.wave['Clam_chute_remove'].max() - self.wave['IC_scan_start'].min())/60,
                      sum(self.df_induct_op['Idle_time'])/60, sum(self.df_chute_op['Idle_time'])/60,\
                      sum(self.sim.cap_indicator) / 60,\
                      (sum(self.sim.cap_indicator) / len(self.sim.cap_indicator))/60,\
                      "{:.2%}".format((sum(self.sim.cap_indicator) / 60)/((self.wave['Clam_chute_remove'].max() - self.wave['IC_scan_start'].min())/60)),\
                      "{:.2%}".format(((sum(self.sim.cap_indicator) / len(self.sim.cap_indicator))/60)/((self.wave['Clam_chute_remove'].max() - self.wave['IC_scan_start'].min())/60))
                    ]
        })
                      
        
        self.zones = pd.DataFrame(list(self.sim.chute_station.chute_zone.items()), columns=['Assigned_chute', 'Zone'])
        self.belt_cap_indicator = pd.DataFrame({'Operator': range(1, self.induct_op + 1), 'Delay': self.sim.cap_indicator})
        
        
    def save_data(self):

        file_name = f"Wave{self.wave['WaveId'][0]}_{self.induct_op}InductOP_{self.chute_op}ChuteOP_{self.emptying_threshold}Threshold"
        writer = pd.ExcelWriter(f'{file_name}.xlsx', engine='xlsxwriter')
        

        # file_name = f"Wave{self.wave['WaveId'][0]}_{self.induct_op}InductOP_{self.chute_op}ChuteOP_{self.emptying_threshold}Threshold"
        # writer = pd.ExcelWriter(f'Rate\{file_name}.xlsx', engine='xlsxwriter')
        self.summary.to_excel(writer, sheet_name='Summary', index=False)
        self.wave[self.col].to_excel(writer, sheet_name='Wave_Times', columns = self.col, index=False)
        self.ic_stats.to_excel(writer, sheet_name='IC_Stats')
        self.order_stats.to_excel(writer, sheet_name='Order_Stats')
        self.started_after_chute.to_excel(writer, sheet_name='Chutes_Overlap', index=False)
        self.df_induct_op.to_excel(writer, sheet_name='Induction_Op', index=False)
        self.belt_cap_indicator.to_excel(writer, sheet_name='Belt_Delay', index=False)
        self.df_chute_op.to_excel(writer, sheet_name='Chute_Op', index=False)
        self.zones.to_excel(writer, sheet_name='Zones', index=False)
        writer.close()
        
    def get_stats(self):
        
        self.chute_check()
        self.op_metrics()
        self.chutes_packout()
        self.num_chute_used()
        self.fulfill_stats()
        self.save_data()
