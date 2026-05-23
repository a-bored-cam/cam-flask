def genGrid(dimensions, fillItem):
    boardState = []
    for i in range(dimensions):
        rowTemplate = []
        for j in range(dimensions):
            rowTemplate.append(fillItem)
        boardState.append(rowTemplate)
    return(boardState)

def printBoard(boardState, printNeighborNums=False):
    print('CURRENT BOARD STATE:')
    # print(boardState)
    maxDisplayedDimension = len(list(str((len(boardState) + 1))))
    # print(maxDisplayedDimension)

    # "{:<15}".format(a) - pads something to 15 chars

    print(' ' * (maxDisplayedDimension + 2), end='')
    
    for i in range(len(boardState)):
        print(("{:<" + f'{(maxDisplayedDimension + 1)}' "}").format(i + 1), end='')    

    print()
    for y, row in enumerate(boardState):
        print(("{:>" + f'{(maxDisplayedDimension + 1)}' "}").format(y + 1) + ' ', end='')
        for x, cellState in enumerate(row):
            if printNeighborNums:
                print(f'{cellState}' + ' ' * (maxDisplayedDimension), end=('\n' if x == len(boardState) - 1 else ''))
            else:
                print(('#' if cellState else '-') + ' ' * (maxDisplayedDimension), end=('\n' if x == len(boardState) - 1 else ''))

def checkNeighbors(boardState):
    neighborGrid = genGrid(len(boardState), 0)
    for y, row in enumerate(boardState):
        for x, cellState in enumerate(row):
            
            for dy in range(-1, 2):
                for dx in range(-1, 2):
                    ty, tx = y + dy, x + dx
                    if ((tx >= dimensions or ty >= dimensions or tx < 0 or ty < 0) and not wrapping) or (dx == 0 and dy == 0): continue
                    # print(tx, ty)
                    neighborGrid[y][x] += 1 if boardState[ty % dimensions][tx % dimensions] else 0
    return neighborGrid

def runStep(boardState, neighborGrid):
    nextBoardState = boardState
    for y, row in enumerate(nextBoardState):
        for x, cellState in enumerate(row):
            numNeighbors = neighborGrid[y][x]
            if cellState and (numNeighbors < 2 or numNeighbors > 3): nextBoardState[y][x] = False
            if not cellState and (numNeighbors == 3): nextBoardState[y][x] = True
            
    return nextBoardState

dimensions = 12
wrapping = False

inp = ''
while inp != 'q':
    boardState = genGrid(dimensions, False)

    while True: # doing while inp != 'r' doesn't work here, there needs to be a manual break otherwise the loop will try to run
        print()
        printBoard(boardState)
        inp = input(f'Enter a row and column to toggle state, or press enter to step simulation (format coordanites as x,y | r to clear and restart | q to quit | w to turn {'off' if wrapping else 'on'} wrapping): ')
        if inp == 'r' or inp == 'q':
            break
        elif inp == '': # handle simulation steps
            neighborGrid = checkNeighbors(boardState)

            nextBoardState = runStep(boardState, neighborGrid)

            boardState = nextBoardState

            # printBoard(neighborGrid, True)
            # printBoard(boardState)
            continue
        elif inp == 'w':
            wrapping = not wrapping
        else: # manual edits (input is not a custom command, so we assume it's a coordanite)
            try: 
                split = (inp.strip().split(','))
                x, y = int(split[0]) - 1, int(split[1]) - 1
                # print(x, y)
            except:
                print('Invalid input format.')
                continue
            if (x >= dimensions or y >= dimensions or x < 0 or y < 0):
                print('Invalid input range.')
                continue
            boardState[y][x] = not boardState[y][x]
