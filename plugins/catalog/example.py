def setup(client):
    @client.on_message()
    async def example_handler(client, event):
        text = str(getattr(event, "text", "") or "").strip()

        if text == "آزمایش افزونه":
            print("افزونه نمونه با موفقیت فعال شد.")
