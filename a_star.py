# Nathaniel Alden Homans Youngren
# September 13, 2023

import numpy as np
from time import time, perf_counter

# NOTE: INSTRUCTIONS
#
# 1. Initialize the class with the desired grid size, start and end positions, and default cost.
# 2. Adjust the cost of traversing individual cells by modifying the cost_grid, negative values are considered impassable.
# 3. If using portals, add them to the portals dict.
# 4. Manually call search_cell() to seed a starting cell.
# 5. Step() the simulation until a path is found or no more cells can be traversed.
# 6. Examine pathfinding results with reconstruct_path(), step_count, step_time, heuristic_count and path_length.
#

# TODO: Implement non-grid version of A* (i.e. for a continuous space or graph)
# TODO: Use numba to optimize speed?
# TODO: Storing a start_pos is potentially redundant, as multiple starts could be used.
# TODO: Consider allowing for multiple end positions as well, which must all be reached.

# TODO: Consider a dict to store parents? (i.e. {pos: parent_pos})
# TODO: Alternately, consider a grid to store portals? (i.e. portals[x, y] = (x, y))


class HeuristicTimeout(Exception):
    """ Raised when the naive portal heuristic exceeds its time limit. """


class A_Star():
    
    def __init__(self, w:int=20, h:int=20,
                 start_pos:(int, int)=None,
                 end_pos:(int, int)=None,
                 default_cost:int=1) -> None:
        
        # Pathfinding variables
        self.w, self.h = w, h               # Width and height of cell grid
        self.start_pos = start_pos          # Start position
        self.end_pos = end_pos              # End position
        self.default_cost = default_cost    # Default cost multiplier of moving through a cell
                                            #   Negative cell costs are considered impassable
                                            #   Lower cost cells contribute to a shorter overall path, and are prioritized

        # Cell grids
        self.state_grid = np.zeros((self.w, self.h), dtype=int)                             # Holds status of each cell, 0 = unsearched, 1 = searched, -1 = traversed
        self.cost_grid = np.full((self.w, self.h), fill_value=self.default_cost, dtype=int) # Cost to travel through each cell, used to define terrain
        self.h_grid = np.full((self.w, self.h), fill_value=np.iinfo(int).max, dtype=int)    # Heuristic distance from each cell to the end, (could be precomputed)
        self.g_grid = np.full((self.w, self.h), fill_value=np.iinfo(int).max, dtype=int)    # Distance from start to each cell, based on shortest path found so far
        self.p_grid = np.full((self.w, self.h, 2), fill_value=-1, dtype=int)                # Parent of each cell, used to reconstruct path. (stored as (x, y) coords)
        
        # Pathfinding stats
        self.step_count = 0      # Number of steps taken
        self.step_time = 0       # Cumulative time spent stepping
        self.heuristic_count = 0 # Number of times a distance heuristic has been calculated
        self.path_length = 0     # Length of the path found
        self.last_path = []      # List of cells traversed in the last step

        
    @property
    def f_grid(self):
        # The sum of g and h for each cell, used to determine which cell to traverse next.
        return np.add(self.h_grid, self.g_grid)


    @property
    def finished(self):
        # True if there is an end position and it has been traversed.
        # Does not check if the end position is reachable, only if it has been traversed.
        return self.end_pos is not None and self.state_grid[self.end_pos] == -1

    @property
    def blocked(self):
        # True if there are no more cells to traverse and the end has not been found.
        return not (any(self.state_grid.flatten() == 1) or self.finished)


    def step(self):
        """ Progress pathfinding by one step, selecting and traversing a single cell.

        Returns:
            (int, int): Coordinate of cell traversed. None, if no more cells can be traversed.
        """

        if self.finished: # If we have reached the end, stop stepping.
            return self.end_pos
        
        if self.blocked: # No searched cells to traverse.
            self.last_path = []
            return None                                     # NOTE: Could also return start_pos
        
        st = time()                                         # Start timer
        
        next_pos = self.select_next_pos()                   # Find next cell to traverse
        self.search_neighbors(next_pos)                     # Add neighbors to searched cells
        self.state_grid[next_pos] = -1                      # Mark cell as traversed
        
        self.step_count += 1                                # Increment step counter
        self.last_path = self.reconstruct_path(next_pos)    # Reconstruct path to cell
        
        self.path_length = max(self.path_length, self.g_grid[next_pos]/10)  # Divide by 10 to remove the heuristic scalar
        
        self.step_time += time() - st                       # Stop timer and add to cumulative time
        
        return next_pos


    def select_next_pos(self):
        """ Selects most promising cell from viable searched cells.
                > Searched cells -> lowest f -> lowest h
                > i.e. Searched but untraversed cell that may be on a shortest path and is closest to the end.

        Returns:
            tuple: (int x, int y) coordinate of next cell to traverse
        """
        masked_f = np.ma.masked_where(self.state_grid != 1, self.f_grid)         # Mask to only searched cells
        masked_h = np.ma.masked_where(masked_f != np.min(masked_f), self.h_grid) # Mask further to only cells with the lowest f
        return_pos = np.argmin(masked_h)                                         # Return argument that is closest to the end cell
        return tuple(np.unravel_index(return_pos, self.h_grid.shape))            # Return coordinate in 2D
    
    
    def search_neighbors(self, pos):
        """ Searches all direct neighbors of a given cell.
                > x = origin, o = neighbor, . = not added
            . . . . .
            . o o o .
            . o x o .
            . o o o .
            . . . . .
        Args:
            pos (int, int): origin cell
        """
        for w in range(-1, 2):
            for h in range(-1, 2):
                if w == 0 and h == 0: # Skip if origin cell
                    continue
                
                neighbor_pos = (pos[0] + w, pos[1] + h)
                self.search_cell(neighbor_pos, pos)


    def search_cell(self, pos, prev_pos=None):
        """ Calculate f, g, and h values for a given cell and set its state to searched.

        Args:
            pos (int, int): Position of cell to add
            prev_pos ((int, int), optional): Position of parent cell, to track prior path. Defaults to None.
        """
        # If position is not in grid, abort.
        if pos[0] < 0 or pos[0] >= self.w or pos[1] < 0 or pos[1] >= self.h:
            return
        
        # If cost of cell is negative, it is considered impassable.
        if self.cost_grid[pos] < 0:
            return
        
        # If cell has already been traversed, abort.
        if self.state_grid[pos] == -1:
            # NOTE: This should only happen if we start modifying the terrain at runtime, or introduce new features.
            return
        
        # If we have not yet calculated the distance from this cell to the end, do so now
        if self.h_grid[pos] == np.iinfo(int).max:
            self.h_grid[pos] = self.distance_heuristic(pos, self.end_pos)
        
        
        if prev_pos is None:
            # If we have no parent cell, the distance from our parent is 0 and we do NOT update p_grid.
            self.g_grid[pos] = 0
            
        else:
            # Calculate distance from start position to this cell
            #   > g = (distance from prev cell to start) + (distance from this cell to prev cell * cost of this cell)
            g = self.calculate_g(pos, prev_pos)
            
            # Update g_grid and parent if g is shorter than the previous g
            if g < self.g_grid[pos]:
                self.p_grid[pos] = prev_pos
                self.g_grid[pos] = g
        
        # Cell will remain searched until it is traversed or pathfinding ends.
        self.state_grid[pos] = 1

    
    def calculate_g(self, pos, prev_pos):
        """ Calculate the cumulative traversed distance to a new cell.

        Args:
            pos (int, int): New cell being added to path.
            prev_pos (int, int): Parent cell.

        Returns:
            int: The stored distance from start to prev_pos plus
                    the heuristic distance from prev_pos to pos (multiplied by traversal cost).
        """
        if prev_pos is None:
            return 0
        else:
            return self.g_grid[prev_pos] + self.distance_heuristic(prev_pos, pos) * self.cost_grid[pos]
    
    
    def distance_heuristic(self, pos1, pos2, orthogonal_cost=10, diagonal_cost=14, increment_count=True):
        """ Provides a heuristic distance between 2 cells, assuming no obstructions.
            One cell of diagonal movement costs 14, horizontal/vertical movement is 10.
                > This is roughly sqrt(2) and 1, upscaled to remove float innacuracy.
                > Diagonal movement is the most efficient way to travel, and will be prioritized.
                
        Args:
            pos1 (int, int): Cell coordinate.
            pos2 (int, int): Cell coordinate.
            orthogonal_cost (int, optional): Cost of horizontal/vertical travel. Defaults to 10.
            diagonal_cost (int, optional): Cost of diagonal travel. Defaults to 14.
            increment_count(bool, optional): If True, increment the heuristic_count. Defaults to True.

        Returns:
            int: Heuristic distance between pos1 and pos2.
        """
        self.heuristic_count += increment_count
        
        # Convert to distance vector
        vector = np.abs(np.array(pos1) - np.array(pos2))
        
        # Orthogonal movement is the difference between h and v travel, diagonal is the overlap.
        return int(orthogonal_cost * abs(vector[0] - vector[1]) + diagonal_cost * min(vector))


    def reconstruct_path(self, pos):
        """ Generates the list of parent cells leading up to pos.

        Args:
            pos (int, int): Cell coordinate.

        Returns:
            [(int, int), ...]: A list of cell coordinates, from the original parent of pos to pos.
        """
        path = [pos]
        
        # If we encounter a coordinate containing -1, we reached a cell with no parent (i.e. start_pos)
        while -1 not in self.p_grid[pos]:
            pos = tuple(self.p_grid[pos])
            path.append(pos)
            
        return path[::-1] # Reversed to give path from start -> end
        

#
#
# # # # # # # # # # # # #
#  A* with Portals      #
# # # # # # # # # # # # #
#
#

class A_Star_Portals(A_Star):
    
    def __init__(self, w:int=20, h:int=20,
                 start_pos:(int, int)=None,
                 end_pos:(int, int)=None,
                 default_cost:int=1,
                 h_mode='standard',
                 naive_timeout:float=3.0) -> None:
        """ Initialize A* with portals.

        Args:
            w (int, optional): Width of cell grid. Defaults to 20.
            h (int, optional): Height of cell grid. Defaults to 20.
            start_pos (int, int, optional): Starting position, may be set after initialization. Defaults to None.
            end_pos (int, int, optional): End position, may be set after initialization. Defaults to None.
            default_cost (int, optional): Default cost multiplier of moving through a cell. Defaults to 1.
            h_mode (str, optional): Determines the method of heuristic calculation. Defaults to 'standard'.
                        (n = number of portals)
                                O(n^2)  > 'standard' stores and reuses the portal heuristic distances to the end position (as it is the most common query)
                                O(n^2)  > 'store_all'  stores and reuses calculated portal heuristics for all queried target positions (most memory intensive)
                                O(n^2)  > 'store_none' recalculates portal heuristics for each queried target position (least memory intensive)
                                O(n!)   > 'naive' uses my initial costly recursive algorithm (highest)
            naive_timeout (float, optional): Seconds a single step() or search_cell() call may spend in the 'naive' heuristic
                        before the search is aborted (sets 'aborted'). Defaults to 3.0.
        """
        super().__init__(w, h, start_pos, end_pos, default_cost)
        
        # Dict of portal entrances and exits, stored as (x, y) coordinates
        self.portals = {}
        
        self.stored_portal_h = {} # Dict of precalculated portal heuristics for each queried target position
        self.portal_query_counts = {}
        self.portal_sort_count = 0
        
        # # # # # # # # # # # # #
        # Testing variables
        self.h_mode = h_mode
        
        # Naive heuristic time limit, an exceeded limit aborts the search (see _run_timed)
        self.naive_timeout = naive_timeout
        self.aborted = False        # True if the search was aborted by the naive heuristic time limit
        self._deadline = None       # perf_counter() value after which the naive heuristic gives up
        self._timed_depth = 0       # Nesting depth of _run_timed calls
    
    
    def step(self):
        """ Progress pathfinding by one step, or return None if the search was aborted. """
        if self.aborted:
            return None
        return self._run_timed(super().step)
    
    
    def search_cell(self, pos, prev_pos=None):
        """ Search a cell, aborting the search if the naive heuristic exceeds its time limit. """
        if self.aborted:
            return
        return self._run_timed(super().search_cell, pos, prev_pos)
    
    
    def _run_timed(self, fn, *args):
        """ Call fn, giving the whole outermost call (not each heuristic) a single naive heuristic time limit.
                On timeout, the search is flagged as aborted and its state may be partially updated, so it should be reset.
        """
        outermost = self._timed_depth == 0
        if outermost and self.h_mode == 'naive':
            self._deadline = perf_counter() + self.naive_timeout
        
        self._timed_depth += 1
        try:
            return fn(*args)
        except HeuristicTimeout:
            if not outermost: # Let the outermost call handle it
                raise
            self.aborted = True
            return None
        finally:
            self._timed_depth -= 1
            if outermost:
                self._deadline = None
    

    
    
    def search_neighbors(self, pos):
        """ Seach neighbors of a given cell, and if the cell is a portal, search the corresponding exit cell as well.

        Args:
            pos (int, int): _description_
        """
        super().search_neighbors(pos)
        
        # If the cell is a portal, search the corresponding exit cell as well.
        if pos in self.portals:
            self.search_cell(self.portals[pos], pos)
    
    
    def distance_heuristic(self, pos1, pos2, **kwargs):
        """ Calculates distance between cells, with the additional consideration of multi-portal shortcuts.
                The specifics of the portal heuristic calculation are determined by the state of the 'self.h_mode' class variable.
                This version of the heuristic is more expensive than the non-portal version if portals are present.
                This version (as portals are one-way) is specifically the distance from pos1 to pos2, not vice-versa.

        Args:
            pos1 (int, int): Cell coordinate.
            pos2 (int, int): Cell coordinate.
            naive (bool, optional): If True, use the naive recursive portal heuristic. Defaults to False.
            **kwargs: Additional arguments to pass to super().distance_heuristic()
                > orthogonal_cost (int, optional): Cost of horizontal/vertical travel. Defaults to 10.
                > diagonal_cost (int, optional): Cost of diagonal travel. Defaults to 14.
                > increment_count(bool, optional): If True, increment the heuristic_count. Defaults to True.

        Returns:
            int: Heuristic distance between pos1 and pos2.
        """
        
        # 'naive' employs a slow recursive O(n!) algorithm where n is the number of portals.
        if self.h_mode == 'naive':
            return self.naive_recursive_portal_heuristic(pos1, pos2, portals=self.portals, **kwargs)
        
        # # #
        # The 3 heuristic choices below ALL retrieve or precalculate the heuristic distance from every portal to the target position,
        #   and then return the lowest combined distance-to-portal + portal-to-target value.
        # The portal heuristic precalculations are O(n^2), generally much faster than the naive algorithm.
        # The differences are in which portal heuristics are stored and reused.
        # # #
        
        # 'store_none' stores no portal heuristics, and recalculates them for each target position
        if self.h_mode == 'store_none':
            p_heuristics = self.sort_portal_heuristics(target_pos=pos2)
        
        # 'store_all' stores all calculated portal heuristics, and reuses them if the target position has been queried before.
        # This approach is the only one with scaling memory usage, but also performs the least heuristic calculations.
        elif self.h_mode == 'store_all':
            p_heuristics = self.get_portal_heuristics(pos2)
        
        # 'standard' stores and reuses the heuristic distances from each portal to the end position.
        # All other target points are calculated as needed.
        else:
            if pos2 == self.end_pos:
                p_heuristics = self.get_portal_heuristics(target_pos=pos2)
            else:
                p_heuristics = self.sort_portal_heuristics(target_pos=pos2)
        
        # Begin with the heuristic distance between the two cells, considering no portals.
        distances = [super().distance_heuristic(pos1, pos2, **kwargs)]
        
        # For each portal, append distance-to-portal + portal-to-target.
        for portal_entry, portal_h in p_heuristics.items():
            distances.append(super().distance_heuristic(pos1, portal_entry, **kwargs) + portal_h)
        
        # Return the shortest distance found.
        return min(distances)
    
    
    def get_portal_heuristics(self, target_pos:(int, int)):
        """ If stored heuristics exist for the given target position, return them, otherwise calculate.

        Args:
            target_pos (int, int): Target position for heuristics.

        Returns:
            dict: Dict of (int, int) portal entrance coords to heuristic distances from target point, accounting for shortcuts.
        """
        # Track the number of times each target position is queried.
        self.portal_query_counts[target_pos] = self.portal_query_counts.get(target_pos, 0) + 1
        
        # If the target position has not been queried before, calculate and store the portal heuristics
        if target_pos not in self.stored_portal_h:
            self.stored_portal_h[target_pos] = self.sort_portal_heuristics(target_pos)
            
        return self.stored_portal_h[target_pos]


    def sort_portal_heuristics(self, target_pos:(int, int)=None):
        """ Precalculate the heuristic distance from each portal to the target position.
        
                By repeatedly finalizing the portal with the lowest heuristic distance to the target position,
                and updating the heuristic distance of each remaining portal to reflect any shorter path through it,
                we significantly reduce the number of portal permutations to consider.
                
                 > For n portals, we begin with n heuristic calculations (from exit to target).
                The portal with the lowest distance can not be improved by shortcuts, so we finalize it.
                We then check each remaining portal for a shortcut through it, updating their heuristics, and repeat.
                 > This process makes (n-1) + (n-2) + ... + 1 + 0 = n(n-1)/2 portal heuristic calculations.
                The total number of portal heuristic calculations is therefore n + n(n-1)/2 = n(n+1)/2. (i.e. O(n^2))

        Args:
            target_pos ((int, int), optional): Target cell coordinate. Defaults to None.

        Returns:
            dict: Dict of heuristic distances from each portal to the target position.
        """
        self.portal_sort_count += 1

        if target_pos is None:
            target_pos = self.end_pos
        
        # Tracks shortest known distance from each portal exit to the target position
        portal_target_heuristics = {}

        # Calculate and store the direct heuristic distance from each portal exit to the target position
        #   This is the value we will try to reduce via portal shortcuts
        for p_entry, p_exit in self.portals.items():
                portal_target_heuristics[p_entry] = super().distance_heuristic(p_exit, target_pos)
        
        # Portals whose heuristic distance to the target position may still be reduced
        unfinalized_portals = set(portal_target_heuristics)
        
        # Repeatedly finalize the portal with the lowest heuristic distance, then check the remaining portals for shortcuts through it
        while unfinalized_portals:
            
            # The lowest heuristic distance can not be reduced, as any shortcut must end with a portal exit at least this far from the target
            subp_entry = min(unfinalized_portals, key=portal_target_heuristics.get)
            unfinalized_portals.remove(subp_entry)
            
            # subp_heuristic represents (subp_entry -> target_pos), and may include other shortcuts as we update portal_target_heuristics
            subp_heuristic = portal_target_heuristics[subp_entry]
            
            # For each remaining portal, calculate whether a shortcut exists through the finalized subportal
            for p_entry in unfinalized_portals:
                p_exit = self.portals[p_entry]
                
                # Distance from portal exit to subportal entrance
                dist_to_subportal = super().distance_heuristic(p_exit, subp_entry)
                
                # If (portal_exit -> subp_entry + subp_heuristic) is less than the current heuristic, a shortcut exists.
                #   Update the portal_target_heuristics dict, which may affect which portal is finalized next
                portal_target_heuristics[p_entry] = min(portal_target_heuristics[p_entry], dist_to_subportal + subp_heuristic)
            
        return portal_target_heuristics


    # NOTE: Only used by the 'naive' h_mode (time limited), seemingly accurate but too resource intensive with 10+ portals
    def naive_recursive_portal_heuristic(self, pos1, pos2, portals=None, **kwargs):
        """ Recursive function to calculate the heuristic distance between two cells, considering portal permutations.
                Runtime is O(n!) where n is the number of portals, could potentially be improved.
                One possibility is to store the shortest distance to each portal, and only recurse if that distance can be reduced.

        Args:
            pos1 (int, int): Cell coordinate.
            pos2 (int, int): Cell coordinate.
            portals (dict, optional): Dict of remaining portals to try, reduced by each recursion. Defaults to None.

        Returns:
            int: Heuristic distance between pos1 and pos2
        """
        
        if portals is None:
            portals = self.portals
        
        if self._deadline is not None and perf_counter() > self._deadline:
            raise HeuristicTimeout()
            
        # Begin with the heuristic distance between the two cells
        shortest_dist = super().distance_heuristic(pos1, pos2, **kwargs)
        
        # For each portal, calculate the distance from pos1 to the portal entrance, and from the portal exit to pos2
        for portal_entry, portal_exit in portals.items():
            
            # Calculate distance from pos1 to portal entrance
            to_entrance = super().distance_heuristic(pos1, portal_entry, **kwargs)

            # Avoid pointless recursion if the distance to the portal entrance is longer than the shortest distance
            if to_entrance < shortest_dist:
                
                # Remove portal from dict to prevent infinite recursion
                sub_portals = {en:ex for en, ex in portals.items() if en != portal_entry} # TODO: Is there a faster way to do this?

                # Recursively calculate distance from portal exit to pos2, considering all unused portals
                from_exit = self.naive_recursive_portal_heuristic(portal_exit, pos2, sub_portals, **kwargs)

                # Retain the shortest distance found so far
                shortest_dist = min(shortest_dist, to_entrance + from_exit)
        
        return shortest_dist
    
    
if __name__ == '__main__':
    # Check initialization
    a1 = A_Star()
    a2 = A_Star_Portals()
