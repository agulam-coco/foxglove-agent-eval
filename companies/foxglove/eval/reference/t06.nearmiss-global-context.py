import foxglove
with foxglove.open_mcap('front.mcap', allow_overwrite=True), foxglove.open_mcap('rear.mcap', allow_overwrite=True):
    for i in range(10):
        foxglove.log('/front/scan', {'i': i}); foxglove.log('/rear/scan', {'i': i})
