inp = 'serr cvmmn va gur pnsrgrevn'

alph = ['a', 'b', 'c', 'd', 'e', 'f', 'g', 'h', 'i', 'j', 'k', 'l', 'm', 'n', 'o', 'p', 'q', 'r', 's', 't', 'u', 'v', 'w', 'x', 'y', 'z']

inp_list = list(inp)

for key in range(25):
    new_str = []
    for char in inp_list:
        if char == ' ':
            new_str.append(' ')
            continue
        new_str.append(alph[((alph.index(char)) + key) % 26])

    print(key, ''.join(new_str))