

import simpy

class ResourceEvent(simpy.Event):
    """
    A event for rquesting a resouce.
    Is also a context manager so
    'with' syntax can be use to 
    atomatic release the resource

    event returns a resouce when it succeeds
    """

    def __init__(self, env, request_process, release_process):
        """
        starts the process to get a resouce
        saves processes

        parameters
        ----------
        request_process: process 
            a process to get the resource
        release_process: process
            a process to release a resouce

        """
    

        super().__init__(env)
        
        self.env = env
        self.request_process = request_process
        self.release_process = release_process

        env.process(self._echo())

    def _echo(self):
        """
            process to get a resouce

            triggers this event when process gets the resouce
            returning the resource
        """
        self.request_event = self.env.process(self.request_process())

        resource = yield self.request_event

        # save resouce so it can be released later
        self.resource = resource

        self.succeed(resource)

    def __enter__(self):
        """
        Context enter, returns self
        """
        return self
    
    def __exit__(self, *arg, **karg):
        """
        Context exit

        if the resource request was successful, then
            return the resouce
        else
            cancel the pending resouce request
        """
        if self.request_event.triggered:
            self.release_process(self.resource)
        else:
            self.request_event.cancel()

    
class MyResourcePool():
    """
    Wraps a simpy.Store to behaive more like a simpy.Resouce

    Uses resouces objects that collect usage stats
    """

    def __init__(self, env, recourse_cnt):
        """
        creates a simpy.Store and load it with the desirec
        number of resouces

        parameter
        ---------
        env: simpy.Environment

        resourse_cnt: int
            number of resouces in the pool
        """

        self.env = env
        self._pool = simpy.Store(env)
        self.resources = [] # master list to simplify resouce interation
        self.activities = []
        self.rls = None
        self.sze = None

        for i in range(recourse_cnt):
            resource = self.MyResource(i+1)

            self.resources.append(resource)
            self._pool.put(resource)
    
    def add_resources(self, n):
        curr = len(self.resources)
        for i in range(curr, curr+n):
            resource = self.MyResource(i+1)
            self.resources.append(resource)
            self._pool.put(resource)


    def _request_event(self):
        """
        helper method to get a resouce
        and to update metrics for the resouce
        """

        # print(f'{self.env.now} requesting a resouce')

        request_start = self.env.now

        # using a "with" insures the get gets
        # cancled if this process gets canceled
        with self._pool.get() as req:
            resource = yield req

        request_time = self.env.now - request_start
        resource.req_wait_time += request_time

        idle = self.env.now - resource._relase_time
        resource.idle_time += idle

        # save dispatch time to calc the busy/work time later
        resource._dispatch_time = self.env.now

        resource.busy = True

        # print(f'{self.env.now} resouce {resource.id} has been deployed')
        self.sze = self.env.now

        return resource


    def request(self):
        """
        Creates a event that returns a resouce when a resouce 
        becomes available

        event is also a context manager so it can be uses 
        in a 'with' syntax
        """

        req = ResourceEvent(self.env, self._request_event, self.release)

        return req
        
        

    def release(self, resource):
        """
        Release a resouce and updates it stats
        """

        # print(f'{self.env.now} resouce {resource.id} has been released')
        self.rls = self.env.now
        self.activities.append((resource.id, self.sze, self.rls))

        if resource in self.resources:
            work = self.env.now - resource._dispatch_time
            resource.busy_time += work

            resource._relase_time = self.env.now
            resource.busy = False

            self._pool.put(resource)

        else:
            raise Exception("Trying to release a object that does not belong to pool")


    class MyResource():
        """
        Resouce class for collecting usage stats
        """

        def __init__(self, id):
            """
            initalize collectors and trackers
            """

            self.id = id

            self.busy = False

            self.req_wait_time = 0
            self.busy_time = 0
            self.idle_time = 0

            self._dispatch_time = 0
            self._relase_time = 0
