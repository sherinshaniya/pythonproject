import cv2
import numpy as np
import heapq
import requests
import qrcode
import time
import uuid


def generate_unique_id():
    return str(uuid.uuid4())[:3]  

def create_parking_grid(rows=20, cols=22):
    grid = np.ones((rows, cols), dtype=np.uint8)  

    grid[5, 2:20] = 0
    grid[15, 2:20] = 0  
    grid[5:16, 5] = 0   
    
    for r in [6, 8, 10]:
        grid[r, 5:19] = 0 

    return grid

def generate_parking_slots():
    slots = []
   
    for r in [7, 9, 11]: 
        for c in range(7, 18, 2):
            slots.append((r, c))
    return slots

def heuristic(a, b):
    return abs(a[0] - b[0]) + abs(a[1] - b[1])

def get_neighbors(node, grid):
    neighbors = []
    for dx, dy in [(-1,0), (1,0), (0,-1), (0,1)]:
        nx, ny = node[0] + dx, node[1] + dy
        
        if 0 <= nx < grid.shape[0] and 0 <= ny < grid.shape[1] and grid[nx, ny] == 0:
            neighbors.append((nx, ny))
    return neighbors

def astar(grid, start, goal):
    open_set = []
    heapq.heappush(open_set, (0 + heuristic(start, goal), 0, start))
    came_from = {}
    cost_so_far = {start: 0}
    while open_set:
        _, cost, current = heapq.heappop(open_set)
        if current == goal:
            path = []
            while current in came_from:
                path.append(current); current = came_from[current]
            path.append(start)
            return path[::-1]
        for n in get_neighbors(current, grid):
            new_cost = cost_so_far[current] + 1
            if n not in cost_so_far or new_cost < cost_so_far[n]:
                cost_so_far[n] = new_cost
                heapq.heappush(open_set, (new_cost + heuristic(n, goal), new_cost, n))
                came_from[n] = current
    return None

def find_best_parking_slot(grid, start, parking_slots):
    best_path, best_slot = None, None
    for slot in parking_slots:
 
        approach_node = (slot[0] - 1, slot[1]) 
        
        temp_grid = np.copy(grid)

        for booked in BOOKED_SLOTS:
            temp_grid[booked[0], booked[1]] = 1

        path = astar(temp_grid, start, approach_node)
        
        if path and (best_path is None or len(path) < len(best_path)):
            best_path, best_slot = path, slot
    return best_slot, best_path

def visualize_parking(grid, path, start, slots, selected, booked, unique_id,scale=60):
    rows, cols = grid.shape
    img = np.zeros((rows * scale, cols * scale, 3), dtype=np.uint8)

    img[:] = (30, 30, 30) 

    for r in range(rows):
        for c in range(cols):
            if grid[r, c] == 0:
                cv2.rectangle(img, (c*scale, r*scale), ((c+1)*scale, (r+1)*scale), (200, 200, 200), -1)
                cv2.rectangle(img, (c*scale, r*scale), ((c+1)*scale, (r+1)*scale), (180, 180, 180), 1)

    if path:
        for (r, c) in path:
            
            cv2.rectangle(img, (c*scale, r*scale), ((c+1)*scale, (r+1)*scale), (0, 255, 100), -1)
            cv2.rectangle(img, (c*scale, r*scale), ((c+1)*scale, (r+1)*scale), (0, 200, 0), 2)

    for idx, slot in enumerate(slots):
        r, c = slot
        m = 5 
        if slot in booked:
            cv2.rectangle(img, (c*scale+m, r*scale+m), ((c+1)*scale-m, (r+1)*scale-m), (60, 60, 80), -1)
            cv2.putText(img, "BOOKED", (c*scale + 5, r*scale + int(scale/1.5)), 
                        cv2.FONT_HERSHEY_SIMPLEX, 0.4, (255, 255, 255), 1, cv2.LINE_AA)
        else:
            color = (0, 165, 255) if slot == selected else (255, 255, 255)
            cv2.rectangle(img, (c*scale+m, r*scale+m), ((c+1)*scale-m, (r+1)*scale-m), color, -1)
            cv2.putText(img, f"S{idx+1}", (c*scale + 15, r*scale + 40), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 0), 2)

    cv2.rectangle(img, (start[1]*scale, start[0]*scale), ((start[1]+1)*scale, (start[0]+1)*scale), (255, 50, 50), -1)
    cv2.putText(img, "ENTRY", (start[1]*scale, start[0]*scale - 15), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 0), 2)
   
    cv2.rectangle(img, (0, 0), (img.shape[1], 50), (0, 0, 0), -1) 
    cv2.putText(img, "QRCODE PARKING HUB", (int(img.shape[1]/4), 35), cv2.FONT_HERSHEY_SIMPLEX, 0.9, (255, 255, 255), 2, cv2.LINE_AA) 
    cv2.putText(img, f"ID: {unique_id}", (20, 35), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 255), 2)
   
    cv2.rectangle(img, (0, img.shape[0]-60), (img.shape[1], img.shape[0]), (0, 0, 0), -1)
    cv2.putText(img, f"TARGET: S{slots.index(selected)+1} | NAVIGATING...", (20, img.shape[0]-25), 
                cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 255), 2)

    total_available = len(slots) - len(booked)

    cv2.putText(img, f"AVAILABLE: {total_available}/{len(slots)}", (img.shape[1] - 250, img.shape[0] - 25), 
            cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2)

    return img

IMGBB_API_KEY = "67693f596e7ccb92655784bc35156ab6"

def upload_imgbb(image_path):
    print(f"Uploading {image_path} to Cloud... please wait.")
    try:
        with open(image_path, "rb") as f:
            response = requests.post("https://api.imgbb.com/1/upload", data={"key": IMGBB_API_KEY}, files={"image": f}, timeout=15) # Increased timeout
        return response.json()["data"]["url"] if response.status_code == 200 else None
    except requests.exceptions.Timeout:
        print("Upload timed out after 15 seconds. Generating QR with local text instead.")
        return None
    except Exception as e:
        print(f"An error occurred during upload: {e}. Generating QR with local text instead.")
        return None

def generate_qr(data):
    qr = qrcode.make(data)
    qr.save("parking_qr.png")
    return cv2.imread("parking_qr.png")

if __name__ == "__main__":
    grid = create_parking_grid()
    START = (5, 2)
    PARKING_SLOTS = generate_parking_slots()
    BOOKED_SLOTS = [] 

    print("Autonomous Slot Finder Simulation Started...")

    while True:
        available_slots = [s for s in PARKING_SLOTS if s not in BOOKED_SLOTS]
        if not available_slots:
            print("No more available parking slots in this section.")
            break

        best_slot, best_path = find_best_parking_slot(grid, START, available_slots)

        if best_slot is None:
            print("Could not find a path to any available slot from the entry point.")
            break
        
        unique_id = generate_unique_id()

        filename = f"parking_result_{int(time.time())}.png"
        img = visualize_parking(grid, best_path, START, PARKING_SLOTS, best_slot, BOOKED_SLOTS, unique_id)
        cv2.imwrite(filename, img)
        url = upload_imgbb(filename)
        qr_data = url if url else f"Slot: S{PARKING_SLOTS.index(best_slot)+1} (No Cloud Map)"
        
        qr_img = generate_qr(qr_data)
        
        cv2.imshow("QR Code - Scan for Map", cv2.resize(qr_img, (350, 350)))
        
        if url:
            print(f"QR Generated! Scan this code or open: {url}")
        else:
            print("QR Generated with local slot info (cloud upload failed).")

        BOOKED_SLOTS.append(best_slot)
        
        
        print("Path shown to next available slot. Press any key to find the next slot or 'q' to quit.")
        if cv2.waitKey(0) & 0xFF == ord('q'):
            break

    cv2.destroyAllWindows()