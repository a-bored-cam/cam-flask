from socket import gethostname

print(gethostname().split('.')[0])