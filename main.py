# /// script
# dependencies = [
#     "numpy",
# ]
# ///

# Nathaniel Alden Homans Youngren
# September 13, 2023

import asyncio
from time import perf_counter

import numpy as np
import pygame as pg
from a_star import A_Star_Portals
import display_vars as dv
from platform_web import IS_WEB
from hud import log, fmt_pos, draw_log, draw_help

# # # # # # # # # # # # # # # # # # # # # # # # # # # # # #
#                   # INSTRUCTIONS: #                     #
# # # # # # # # # # # # # # # # # # # # # # # # # # # # # #
# 1. Left click to set start position and end position.

# 2. Set cell costs with left click, reset costs with right click. (Select cost with 0-9 keys)

# 3. Place portal entrances and exits with 'p' key. (Must be paired)

# 4. Press spacebar to start the simulation.
#       (Continue to step with spacebar if manual control is enabled, toggle to manual with 'm' key)

# 5. Press 'r' to reset the pathfinding, or escape to quit (desktop only). (Shift+'r' to reset fully)
#       (Additional controls are listed below)


# # # # # # # # # # # # # # # # # # # # # # # # # # # # # #
#                   # ALL CONTROLS: #                     #
# # # # # # # # # # # # # # # # # # # # # # # # # # # # # #
# m1 -> Set start position, then end position, then change cell cost
# m2 -> Reset cells to default cost

# 'p' -> Place portal entrance and exit

# '1' ... '9' -> Change cost of placed cells to 1 - 9
# '0' -> Change cost of placed cells to -1 (walls)

# 'f' -> Toggle search display
# 'g' -> Toggle path display

# 'd' -> Toggle text display
# 'y' -> Toggle text content (coords, cost/portal, heuristics)

# 'm' -> Toggle manual control
# 't' -> Toggle heuristic testing
# 'c' -> Cycle heuristic mode manually

# 'l' -> Toggle on-screen log (off by default)
# 'h' -> Toggle help window

# ' ' -> Start simulation, or step if manual control is enabled
# 'r' -> Reset pathfinding
# 'R' -> Reset completely
# ESC -> Quit (desktop only, close the tab in a browser)


# # # # # # # # # # # # # # # # # # # # # # # # # # # # # #
#                        # SETUP: #                       #
# # # # # # # # # # # # # # # # # # # # # # # # # # # # # #

# PATHFINDING VARS
GRID_W, GRID_H = 25, 25     # Grid size
DEFAULT_COST = 1            # Default cost of cells
COST_DICT = {pg.K_0: -1,    # Dict mapping keypress to cell cost
             pg.K_1: 1,
             pg.K_2: 2,
             pg.K_3: 3,
             pg.K_4: 4,
             pg.K_5: 5,
             pg.K_6: 6,
             pg.K_7: 7,
             pg.K_8: 8,
             pg.K_9: 9}

# STEP SPEED VARS
STEPS_PER_SECOND = 200       # Number of steps per second (if manual control is disabled)
STEPS_PER_FRAME = 0         # Maximum steps per frame update (if < 1, no limit)
STEP_MS_PER_FRAME = 50      # Maximum time (ms) spent auto-stepping per frame, keeps slow heuristics from freezing the display
FPS = 60                    # Frame rate cap
MAX_FRAME_MS = 100          # Longest frame time counted toward auto-stepping (avoids a burst of steps after a stall)

# Dict to track state information, avoids individual global variables or passing/returning many arguments.
STATE_DICT =   {'manual_control': False,    # If true, manual control is enabled (If false, auto-step is enabled)
                
                'test_heuristics': False,    # If true, cycle through all heuristic modes and print results.
                'heuristic_test_index': 0,  # Index of current heuristic mode being tested
                
                'cell_cost': -1,            # Cost of cells placed with left click
                
                'show_text': True,          # If true, show text on mouseover
                'text_content': 0,          # 0 = coords, 1 = cost/portal, 2 = heuristics,
                
                'show_search': True,        # If true, show searched/traversed cells
                'show_path': True,          # If true, show path cells
                
                'show_log': False,          # If true, show the on-screen log
                'show_help': False,         # If true, show the help window (otherwise, a one line hint)
                
                # Internal state vars
                'running': True,            # Main loop control
                'searching': False,         # Pathfinding loop control
                'reported': False,          # True once a blocked or aborted search has been logged
                'resetting': 2,             # Reset pathfinding flag (1 = pathfinding reset, 2 = full reset)
                
                'temp_portal': None,        # Temp var to store portal start position during portal creation
                }


# TESTING VARS
HEURISTIC_MODE_TEST_ARGS = ['standard', 'store_all', 'store_none', 'naive']

# DISPLAY VARS
SQUARE_CELLS = True         # If true, cells will always be square

# DISPLAY CONSTANTS
CELL_W, CELL_H = dv.SCREEN_W / GRID_W, dv.SCREEN_H / GRID_H
if SQUARE_CELLS: CELL_W = CELL_H = min(CELL_W, CELL_H)
ORIGIN_X = (dv.SCREEN_W - CELL_W * GRID_W) / 2
ORIGIN_Y = (dv.SCREEN_H - CELL_H * GRID_H) / 2

PORTAL_COLORS = [] # Used to store randomly generated portal colors
TEXT_CONTENT_NAMES = ['coords', 'cost/portal', 'heuristics'] # Names of STATE_DICT['text_content'] values

def on_off(value):
    return 'on' if value else 'off'

def add_portal_color():
    PORTAL_COLORS.append(list(np.random.random(size=3) * 256)) # Randomly generate a color for the portal


async def main():
    # Var to store the current pathfinding simulation
    sim = None
    
    # Initialize pygame window
    pg.init()
    screen = pg.display.set_mode((dv.SCREEN_W, dv.SCREEN_H))

    # Initialize font
    pg.font.init()
    font = pg.font.Font(dv.TEXT_FONT, dv.TEXT_SIZE)
    ui_font = pg.font.Font(dv.TEXT_FONT, dv.UI_TEXT_SIZE)

    # Frame clock, and accumulated time (ms) not yet converted into auto-steps
    clock = pg.time.Clock()
    step_budget_ms = 0.0
    ms_per_step = 1000 / STEPS_PER_SECOND

    # Main loop
    while STATE_DICT['running']:
        
        # Convert elapsed frame time into a number of auto-steps
        step_budget_ms += min(clock.tick(FPS), MAX_FRAME_MS)
        steps_due = int(step_budget_ms // ms_per_step)
        step_budget_ms -= steps_due * ms_per_step
        
        # Reset the simulation if flagged
        if STATE_DICT['resetting']:
            sim = reset_sim(sim, STATE_DICT['resetting'])
            STATE_DICT['resetting'] = 0
        
        # Update window title
        pg.display.set_caption(f'A* Pathfinding [{sim.h_mode}]: steps: {sim.step_count} ~ heuristic count: {sim.heuristic_count} ~ length: {sim.path_length}')
        
        # Handle input events
        parse_events(sim, steps_due)
        
        # Draw current state of pathfinding sim
        draw_state(screen, sim)

        # Draw text at mouse position
        if STATE_DICT['show_text']:
            draw_mouse_text(screen, font, sim)
        
        # Draw the on-screen log and help window
        if STATE_DICT['show_log']:
            draw_log(screen, ui_font)
        draw_help(screen, ui_font, STATE_DICT['show_help'])
        
        # Update display
        pg.display.flip()
        
        # Yield to the browser event loop (required by pygbag, harmless on desktop)
        await asyncio.sleep(0)
        
        # If heuristic testing is enabled, cycle through heuristic modes when the simulation finishes
        if STATE_DICT['searching'] and \
            STATE_DICT['test_heuristics'] and \
                (sim.finished or sim.blocked or sim.aborted) and \
                    STATE_DICT['heuristic_test_index'] < len(HEURISTIC_MODE_TEST_ARGS)-1:
            
            # Initialize a new sim using the next heuristic mode
            STATE_DICT['heuristic_test_index'] += 1
            STATE_DICT['reported'] = False
            sim = copy_sim(sim, search=True)
            log('TEST', f'Heuristic mode: {sim.h_mode}')
    
    pg.quit()
    
    
def parse_events(sim: A_Star_Portals, steps_due=0):
    """ Handle pygame events and update the simulation/visualization accordingly.
        Simulation is stepped inside this function, either manually or automatically.

    Args:
        sim (A_Star_Portals): Pathfinding simulation to update.
        steps_due (int, optional): Number of auto-steps owed this frame (if manual control is disabled).
    """
    
    step_count = 0 # Used to track/limit the number of steps per frame
    
    # Handle input events
    for event in pg.event.get():
        
        # Handle quit event
        if event.type == pg.QUIT:
            STATE_DICT['running'] = False
        
        # On left click, set start/end if they are not yet set
        elif event.type == pg.MOUSEBUTTONDOWN:
            clicked_cell = get_cell(event.pos)
            if sim.start_pos is None:
                sim.start_pos = clicked_cell
                log('SETUP', f'Start: {fmt_pos(clicked_cell)}')
                
            elif sim.end_pos is None:
                sim.end_pos = clicked_cell
                log('SETUP', f'End: {fmt_pos(clicked_cell)}')
                
        # Handle keypresses
        elif event.type == pg.KEYDOWN:
            
            # # # # # # # # # # # # # # # # # # # # # # # # # # # # # # # # 
            # Escape key quits (a browser tab can not be exited by the page, so ignore it there)
            if event.key == pg.K_ESCAPE:
                if not IS_WEB:
                    STATE_DICT['running'] = False
            
            # # # # # # # # # # # # # # # # # # # # # # # # # # # # # # # # 
            # R key resets the simulation at the beginning of the next main loop
            elif event.key == pg.K_r:
                STATE_DICT['resetting'] = 1
                if event.unicode == 'R': STATE_DICT['resetting'] = 2
            
            # # # # # # # # # # # # # # # # # # # # # # # # # # # # # # # # 
            # M key toggles manual control
            elif event.key == pg.K_m:
                STATE_DICT['manual_control'] = not STATE_DICT['manual_control']
                log('MODE', f'Manual stepping: {on_off(STATE_DICT["manual_control"])}')
            
            # # # # # # # # # # # # # # # # # # # # # # # # # # # # # # # # 
            # T key toggles heuristic testing
            elif event.key == pg.K_t:
                STATE_DICT['test_heuristics'] = not STATE_DICT['test_heuristics']
                STATE_DICT['heuristic_text_index'] = 0
                log('MODE', f'Heuristic testing: {on_off(STATE_DICT["test_heuristics"])}')
            
            # # # # # # # # # # # # # # # # # # # # # # # # # # # # # # # # 
            # C key cycles between heuristic modes manually
            elif event.key == pg.K_c:
                if STATE_DICT['test_heuristics']:
                    log('MODE', 'Heuristic mode is automatic while testing')
                else:
                    STATE_DICT['heuristic_test_index'] = (STATE_DICT['heuristic_test_index'] + 1) % len(HEURISTIC_MODE_TEST_ARGS)
                    sim.h_mode = HEURISTIC_MODE_TEST_ARGS[STATE_DICT['heuristic_test_index']]
                    log('MODE', f'Heuristic mode: {sim.h_mode}')
            
            # # # # # # # # # # # # # # # # # # # # # # # # # # # # # # # # 
            # H key toggles the help window
            elif event.key == pg.K_h:
                STATE_DICT['show_help'] = not STATE_DICT['show_help']
                log('UI', f'Help: {on_off(STATE_DICT["show_help"])}')
            
            # # # # # # # # # # # # # # # # # # # # # # # # # # # # # # # # 
            # L key toggles the on-screen log
            elif event.key == pg.K_l:
                STATE_DICT['show_log'] = not STATE_DICT['show_log']
                log('UI', f'Log: {on_off(STATE_DICT["show_log"])}')
            
            # # # # # # # # # # # # # # # # # # # # # # # # # # # # # # # # 
            # D Key toggles text display
            elif event.key == pg.K_d:
                STATE_DICT['show_text'] = not STATE_DICT['show_text']
                log('VIEW', f'Mouse text: {on_off(STATE_DICT["show_text"])}')
            
            # # # # # # # # # # # # # # # # # # # # # # # # # # # # # # # # 
            # Y Key toggles text content
            elif event.key == pg.K_y:
                STATE_DICT['text_content'] = (STATE_DICT['text_content'] + 1) % len(TEXT_CONTENT_NAMES)
                log('VIEW', f'Mouse text content: {TEXT_CONTENT_NAMES[STATE_DICT["text_content"]]}')
            
            # # # # # # # # # # # # # # # # # # # # # # # # # # # # # # # # 
            # G Key toggles path display
            elif event.key == pg.K_g:
                STATE_DICT['show_path'] = not STATE_DICT['show_path']
                log('VIEW', f'Path: {on_off(STATE_DICT["show_path"])}')
                
            # # # # # # # # # # # # # # # # # # # # # # # # # # # # # # # # 
            # F Key toggles search display
            elif event.key == pg.K_f:
                STATE_DICT['show_search'] = not STATE_DICT['show_search']
                log('VIEW', f'Search: {on_off(STATE_DICT["show_search"])}')
                
            # # # # # # # # # # # # # # # # # # # # # # # # # # # # # # # # 
            # 0-9 Keys set cell cost, 0 sets to -1 [walls]
            elif event.key in COST_DICT:
                STATE_DICT['cell_cost'] = COST_DICT[event.key]
                log('SETUP', f'Cell cost: {"wall" if STATE_DICT["cell_cost"] < 0 else STATE_DICT["cell_cost"]}')
            
            # # # # # # # # # # # # # # # # # # # # # # # # # # # # # # # #
            # SPACE Key begins the simulation (also steps if manual control is enabled)
            elif event.key == pg.K_SPACE:
                if sim.start_pos is None or sim.end_pos is None:
                    log('SEARCH', 'Set a start and end first')
                    continue
                
                if not STATE_DICT['searching']: # If start and end are set, begin searching
                    sim.search_cell(sim.start_pos) # Seed search with start_pos
                    STATE_DICT['searching'] = True
                    STATE_DICT['reported'] = False
                    log('SEARCH', f'Started: {fmt_pos(sim.start_pos)} to {fmt_pos(sim.end_pos)}')
                
                # If manual control is enabled, step the simulation
                if STATE_DICT['manual_control'] and not sim.finished:
                    if not 0 < STEPS_PER_FRAME <= step_count:
                        _ = sim.step()
                        step_count += 1
            
            # # # # # # # # # # # # # # # # # # # # # # # # # # # # # # # #
            # P Key places portal entrance and exits
            elif event.key == pg.K_p:
                
                if STATE_DICT['searching'] or sim.finished:
                    log('PORTAL', 'Locked during search, reset with R')
                
                elif sim.end_pos is None:
                    log('PORTAL', 'Set a start and end first')
                
                # If no portal entrance is stored, set one
                elif STATE_DICT['temp_portal'] is None:
                    portal_entrance = get_cell(pg.mouse.get_pos())
                    STATE_DICT['temp_portal'] = portal_entrance
                    log('PORTAL', f'Entrance: {fmt_pos(portal_entrance)}')
                    
                    # Remove any existing portal at the new location (and its color)
                    if portal_entrance in sim.portals:
                        i = list(sim.portals.keys()).index(portal_entrance)
                        PORTAL_COLORS.pop(i)
                        sim.portals.pop(portal_entrance)
                        log('PORTAL', f'Replaced portal at {fmt_pos(portal_entrance)}')
                    
                # If a portal entrance is stored, add the portal to the sim
                else:
                    portal_exit = get_cell(pg.mouse.get_pos())
                    
                    # Abort if the portal entrance and exit are the same
                    if portal_exit != STATE_DICT['temp_portal']:
                        sim.portals[STATE_DICT['temp_portal']] = portal_exit
                        log('PORTAL', f'Created: {fmt_pos(STATE_DICT["temp_portal"])} to {fmt_pos(portal_exit)}')
                    else:
                        log('PORTAL', 'Cancelled, exit matches entrance')
                    
                    STATE_DICT['temp_portal'] = None # Reset the temp portal entrance
        
        
    # Auto-step the simulation if searching and manual control is disabled
    if STATE_DICT['searching'] and not STATE_DICT['manual_control']:
        frame_start = perf_counter()
        for _ in range(steps_due):
            if sim.finished or sim.aborted or 0 < STEPS_PER_FRAME <= step_count:
                break
            if (perf_counter() - frame_start) * 1000 > STEP_MS_PER_FRAME: # Remaining steps are dropped, not queued
                break
            _ = sim.step()
            step_count += 1
    
    # Log once if the search has stopped without reaching the end
    if STATE_DICT['searching'] and not STATE_DICT['reported']:
        if sim.aborted:
            STATE_DICT['reported'] = True
            log('SEARCH', f'Aborted: {sim.h_mode} heuristic exceeded {sim.naive_timeout:g}s')
        elif sim.blocked:
            STATE_DICT['reported'] = True
            log('SEARCH', 'No path: end is unreachable')
    
    # Adjust any moused-over cell costs if holding left or right click
    #   Only allow cost changes before searching begins
    if not STATE_DICT['searching'] and sim.start_pos is not None and sim.end_pos is not None:
        try:
            clicks = pg.mouse.get_pressed()
            if any(clicks):
                clicked_cell = get_cell(pg.mouse.get_pos())

                if clicked_cell == sim.start_pos or clicked_cell == sim.end_pos:
                    pass
                
                elif clicks[0]: # Left click changes cell cost
                    sim.cost_grid[clicked_cell[0], clicked_cell[1]] = STATE_DICT['cell_cost']
                    
                elif clicks[2]: # Right click resets cell to default
                    sim.cost_grid[clicked_cell[0], clicked_cell[1]] = DEFAULT_COST

        except AttributeError:
            pass
    
    # Print results if the simulation is finished
    if step_count > 0 and sim.finished:
        print_results(sim)


def draw_state(surf, sim):
    """ Draw the current state of the pathfinding simulation to the given surface.
            Renders the contents of each cell, minimizing draw calls at the expense of readability and checks-per-cell.
            Portals are drawn as paired triangles, with direction indicating entrance/exit.

    Args:
        surf (pygame.Surface): Surface to draw to (presumably the screen).
        sim (A_Star_Portals): Simulation from which to get state information.
    """
    surf.fill(dv.BG_COLOR) # Used for grid lines between cells and empty border space.

    # # #
    # Draw cell grid
    
    # Width and height of each cell, minus the border width
    width  = CELL_W - dv.BORDER_PX*2    
    height = CELL_H - dv.BORDER_PX*2
    
    # Draw the highest priority cell feature at each cell coordinate.
    for w in range(GRID_W):
        for h in range(GRID_H):

            x = ORIGIN_X + CELL_W * w           # Top left corner of the cell
            y = ORIGIN_Y + CELL_H * h   
            _x = x + dv.BORDER_PX               # Offset corner by border width
            _y = y + dv.BORDER_PX       
            rect_vars = (_x, _y, width, height) # Rect vars for pg.draw.rect
            
            # Draw the start position.
            if (w, h) == sim.start_pos:
                pg.draw.rect(surf, dv.START_COLOR, rect_vars)
            
            # Draw the end position.
            elif (w, h) == sim.end_pos:
                pg.draw.rect(surf, dv.END_COLOR, rect_vars)
                
            # Draw the last traversed path.
            elif STATE_DICT['show_path'] and (w, h) in sim.last_path:
                i = int(sim.last_path.index((w, h)) in (0, len(sim.last_path)-1))
                pg.draw.rect(surf, dv.PATH_COLORS[i], rect_vars)
                
            # Draw walls.
            elif sim.cost_grid[w, h] < 0:
                pg.draw.rect(surf, dv.WALL_COLOR, rect_vars)
           
           # Draw searched cells.
            elif STATE_DICT['show_search'] and sim.state_grid[w, h] == 1:
                pg.draw.rect(surf, dv.SEARCHED_COLOR, rect_vars)
            
            # Draw traversed cells.
            elif STATE_DICT['show_search'] and sim.state_grid[w, h] == -1:
                pg.draw.rect(surf, dv.TRAVERSED_COLOR, rect_vars)
                
            # Draw empty/unsearched cells.
            else:
                c = dv.CELL_COLOR # Default color
                if sim.cost_grid[w, h] in list(COST_DICT.values()): # Override color based on cell cost.
                    c = dv.COST_COLORS[list(COST_DICT.values()).index(sim.cost_grid[w, h]) - 1]
                
                pg.draw.rect(surf, c, rect_vars)
    
    # # #
    # Draw portals
    
    # Width and height of the portal triangle inset
    triangle_inset_w, triangle_inset_h = CELL_W / 4, CELL_H / 4
    
    # Draw portals as triangles, with direction indicating entrance/exit.
    for i, (p_entrance, p_exit) in enumerate(sim.portals.items()):
        if i > len(PORTAL_COLORS)-1: add_portal_color() # If a portal has no color, add one.
        
        # Draw portal entrances.
        x, y = ORIGIN_X + CELL_W * p_entrance[0], ORIGIN_Y + CELL_H * p_entrance[1]
        pg.draw.polygon(surf, PORTAL_COLORS[i], ((x+triangle_inset_w, y+CELL_H-triangle_inset_h), (x+CELL_W-triangle_inset_w, y+CELL_H-triangle_inset_h), (x+int(CELL_W/2), y+triangle_inset_h)))
        
        # Draw portal exits.
        x, y = ORIGIN_X + CELL_W * p_exit[0], ORIGIN_Y + CELL_H * p_exit[1]
        pg.draw.polygon(surf, PORTAL_COLORS[i], ((x+triangle_inset_w, y+triangle_inset_h), (x+CELL_W-triangle_inset_w, y+triangle_inset_h), (x+int(CELL_W/2), y+CELL_H-triangle_inset_h)))

    # Draw the stored portal entrance if one is being placed.
    if STATE_DICT['temp_portal'] is not None:
        i = len(sim.portals)
        if i > len(PORTAL_COLORS)-1: add_portal_color() # If a portal has no color, add one.
        
        # Draw stored portal entrance.
        x, y = ORIGIN_X + CELL_W * STATE_DICT['temp_portal'][0], ORIGIN_Y + CELL_H * STATE_DICT['temp_portal'][1]
        pg.draw.polygon(surf, PORTAL_COLORS[i], ((x+triangle_inset_w, y+CELL_H-triangle_inset_h), (x+CELL_W-triangle_inset_w, y+CELL_H-triangle_inset_h), (x+int(CELL_W/2), y+triangle_inset_h)))
        
        # Draw line from entrance to mouse position.
        mouse_pos = pg.mouse.get_pos()
        pg.draw.line(surf, PORTAL_COLORS[i], (x+int(CELL_W/2), y+int(CELL_H/2)), mouse_pos, 2)


def draw_mouse_text(surf, font, sim):
    """ Draw text at the mouse position, indicating the cell coordinates or heuristics.

    Args:
        surf (pygame.Surface): Surface to draw text to.
        font (pygame.font.Font): Font to use for text.
        sim (A_Star_Portals): Pathfinding simulation to get heuristics from.
    """
    mouse_pos = pg.mouse.get_pos()
    clicked_cell = get_cell(mouse_pos)
    text_pos = np.add(mouse_pos, dv.TEXT_OFFSET)

    if STATE_DICT['text_content'] == 0: # Show cell coordinates
        text = fmt_pos(clicked_cell)
        
    elif STATE_DICT['text_content'] == 1: # Show cell cost/portal
        text = f'C({int(sim.cost_grid[clicked_cell])})  '
        if clicked_cell in sim.portals:
            text += f'P{fmt_pos(sim.portals[clicked_cell])}'
        
    elif STATE_DICT['text_content'] == 2: # Show cell G/H/F if they are not max
        text = ''
        g_val = int(sim.g_grid[clicked_cell])
        h_val = int(sim.h_grid[clicked_cell])
        
        if g_val != np.iinfo(int).max:
            text += f'G({g_val})  '
        if h_val != np.iinfo(int).max:
            text += f'H({h_val})  '
        if g_val != np.iinfo(int).max and h_val != np.iinfo(int).max:
            text += f'F({g_val + h_val})'
            
    draw_text(surf, text, text_pos, font, dv.TEXT_COLOR, dv.TEXT_ALPHA)


def draw_text(surf, text, pos, font, color, alpha):
    """ Blit text onto the screen at the given position.

    Args:
        surf (pygame.Surface): Surface to draw text to.
        text (str): Text to draw.
        pos (int, int): Coords at which to center the text.
        font (pygame.font.Font): Font to use for text.
        color (int, int, int): RGB color of text.
        alpha (int): Alpha value of text from 0 to 255.
    """
    text_surface = font.render(text, True, color)
    text_surface.set_alpha(alpha)
    rect = text_surface.get_rect()
    rect.center = pos
    surf.blit(text_surface, rect)


def get_cell(pos):
    """ Convert pixel coordinates into cell coordinates.
            Always returns a valid cell coordinate, even if the pixel position is outside the grid.

    Args:
        pos (int, int): Pixel position, presumably from mouse.get_pos()

    Returns:
        (int, int): Cell coordinates, clamped to grid size.
    """
    pos = np.array(pos)
    pos[0] = (pos[0] - ORIGIN_X) / CELL_W
    pos[1] = (pos[1] - ORIGIN_Y) / CELL_H
    np.clip(pos[:1], 0, GRID_W-1, out=pos[:1])
    np.clip(pos[1:], 0, GRID_H-1, out=pos[1:])
    return tuple(int(v) for v in pos) # Plain ints, numpy 2 would display np.int32(...) in text


def print_results(sim: A_Star_Portals):
    """ Summarize the results of pathfinding.

    Args:
        sim (A_Star_Portals): Pathfinding simulation to summarize.
    """
    log('RESULT', f'{sim.h_mode}: {int(sim.step_count)} steps, length {float(sim.path_length):.1f}, {int(sim.heuristic_count)} heuristics')
    log('RESULT', f'Traversed {int(np.count_nonzero(sim.state_grid == -1))}, searched {int(np.count_nonzero(sim.state_grid != 0))}, '
                  f'{sim.step_time:.4f}s total, {sim.step_time / sim.step_count:.4f}s/step')


def copy_sim(sim: A_Star_Portals, search=False):
    """ Duplicates simulation setup into a new simulation.
            Retain start/end positions, cost grid, and portals.

    Args:
        sim (A_Star_Portals): Pathfinding simulation to duplicate.
        
    Returns:
        A_Star_Portals: New simulation with the same setup as the given simulation.
    """
    newsim = A_Star_Portals(w=GRID_W, h=GRID_H, default_cost=DEFAULT_COST, h_mode=HEURISTIC_MODE_TEST_ARGS[STATE_DICT['heuristic_test_index']])
    newsim.start_pos = sim.start_pos
    newsim.end_pos = sim.end_pos
    newsim.cost_grid = sim.cost_grid
    newsim.portals = sim.portals
    
    if search and newsim.start_pos is not None and newsim.end_pos is not None:
        newsim.search_cell(sim.start_pos)
    return newsim


def reset_sim(sim: A_Star_Portals, reset_type=2):
    """ Return a new simulation, reset either partially or fully.

    Args:
        sim (A_Star_Portals): Simulation to copy setup from (if reset_type is 1).
        reset_type (int, optional): If 1, retain start/end/cost_grid/portals from sim.
                                    If 2, return a fresh sim.
                                    Defaults to 2.

    Returns:
        A_Star_Portals: The new simulation.
    """
    if reset_type not in [1, 2]:
        log('RESET', f'Invalid reset type {reset_type}, skipped')
        return sim
    
    if sim is not None: # Nothing to report on the initial setup
        log('RESET', 'Pathfinding' if reset_type == 1 else 'Everything')
    STATE_DICT['heuristic_test_index'] = 0
    STATE_DICT['searching'] = False
    STATE_DICT['reported'] = False
    STATE_DICT['temp_portal'] = None
    
    if STATE_DICT['resetting'] == 1: # Retain start/end/cost_grid/portals from the previous sim
        return copy_sim(sim, search=False)
        
    elif STATE_DICT['resetting'] == 2: # Retain nothing from the previous sim
        return A_Star_Portals(w=GRID_W, h=GRID_H, default_cost=DEFAULT_COST, h_mode=HEURISTIC_MODE_TEST_ARGS[STATE_DICT['heuristic_test_index']])
    
    
if __name__ == '__main__':
    asyncio.run(main())
