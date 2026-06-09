word = 'ROCKETRY'

o = ""
for i, l in enumerate(list(word)):
    o += f'<span class="title-{i}">{l}</span>'

print(o)