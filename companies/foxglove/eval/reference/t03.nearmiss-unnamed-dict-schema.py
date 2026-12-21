import foxglove
from foxglove import Channel
with foxglove.open_mcap('out.mcap', allow_overwrite=True):
    ch = Channel('/battery', schema={'type':'object','properties':{'voltage':{'type':'number'},'percent':{'type':'number'}},'required':['voltage','percent']})
    for i in range(20):
        ch.log({'voltage': 12.6 - 0.01*i, 'percent': 100 - i})
