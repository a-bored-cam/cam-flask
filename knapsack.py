items_data = [(5, 20), (2, 3), (7, 22), (4, 10), (1, 8)]
max_weight = 10


items = []

solution = []

solWeight = 0
solVal = 0



# Put in dictionary, calculates 'density'
for i, item_data in enumerate(items_data):

    item = {
        'id': i,
        'weight':  item_data[0],
        'value':   item_data[1],
        'density': item_data[1] / item_data[0]
    }

    items.append(item)


items = sorted(items, key=lambda x: x['density'], reverse=True)

for item in items:
    if solWeight + item['weight'] > max_weight:
        continue
    solution.append(item)
    solWeight += item['weight']
    solVal += item['value']

print('Solution Order:')
for item in solution:
    print(chr(65 + item['id']))

print()
print(f'Solution Weight: {solWeight}, Solution Value: {solVal}, Solution Density: {round(solVal / solWeight, 2)} $/lb ')
    
    
