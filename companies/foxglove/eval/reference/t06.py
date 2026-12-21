import foxglove
from foxglove import Channel, Context

front_ctx, rear_ctx = Context(), Context()
front = Channel("/front/scan", message_encoding="json", context=front_ctx)
rear = Channel("/rear/scan", message_encoding="json", context=rear_ctx)
with foxglove.open_mcap("front.mcap", allow_overwrite=True, context=front_ctx), \
     foxglove.open_mcap("rear.mcap", allow_overwrite=True, context=rear_ctx):
    for i in range(10):
        front.log({"i": i})
        rear.log({"i": i})
