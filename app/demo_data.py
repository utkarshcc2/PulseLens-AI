"""Realistic e-commerce review sample dataset for GET /api/demo."""

from __future__ import annotations

from typing import TypedDict


class RawReviewRow(TypedDict):
    """Typed representation of an unanalyzed review record."""

    text: str
    rating: int | None
    date: str
    product: str


DEMO_REVIEWS: list[RawReviewRow] = [
    {
        "text": "Absolutely love the Aura ANC Headphones! Sound clarity is incredible, battery easily lasts three days, and it arrived a day early.",
        "rating": 5,
        "date": "2026-11-02",
        "product": "Aura ANC Headphones",
    },
    {
        "text": "Delivery was delayed by 6 days with zero tracking updates. Very frustrating experience even though the blender itself works fine.",
        "rating": 2,
        "date": "2026-11-04",
        "product": "BlendPro 900",
    },
    {
        "text": "The smartwatch looks sleek and tracks workouts accurately. Setup was smooth and the screen is bright outdoors.",
        "rating": 5,
        "date": "2026-11-06",
        "product": "PulseWatch S3",
    },
    {
        "text": "Box arrived crushed and soaked from the rain. Luckily the coffee maker didn't crack, but packaging needs way more protection.",
        "rating": 2,
        "date": "2026-11-08",
        "product": "BrewCraft Drip",
    },
    {
        "text": "Decent desk lamp for the price. Nothing extraordinary, brightness is fine for reading at night.",
        "rating": 3,
        "date": "2026-11-10",
        "product": "LumaDesk Pro",
    },
    {
        "text": "Customer support completely ignored two of my tickets about a defective charger. Still waiting for a real response!",
        "rating": 1,
        "date": "2026-11-12",
        "product": "VoltFast 65W Charger",
    },
    {
        "text": "Best mechanical keyboard I have ever owned. Tactile switches feel amazing and build quality is rock solid.",
        "rating": 5,
        "date": "2026-11-14",
        "product": "KeyForge TKL",
    },
    {
        "text": "Return process took over two weeks and the refund still hasn't hit my card. Terrible post-purchase experience.",
        "rating": 1,
        "date": "2026-11-16",
        "product": "AeroFit Sneakers",
    },
    {
        "text": "Checkout kept crashing on mobile Safari and charged my coupon code twice. Had to retry on desktop.",
        "rating": 2,
        "date": "2026-11-18",
        "product": "PulseLens Store App",
    },
    {
        "text": "Super happy with the air purifier! Noticeably quieter than my old one and my allergies improved within a week.",
        "rating": 5,
        "date": "2026-11-20",
        "product": "PureAir Mini",
    },
    {
        "text": "Too expensive for what you get. Similar insulated bottles cost half as much and keep water cold just as long.",
        "rating": 2,
        "date": "2026-11-22",
        "product": "HydroPeak 1L",
    },
    {
        "text": "Material feels cheap and the zipper broke on the very first trip. Really disappointed with the quality control.",
        "rating": 1,
        "date": "2026-11-24",
        "product": "Nomad Carry-On",
    },
    {
        "text": "Shipping was okay, arrived on the expected date. Product matches the photos, no complaints so far.",
        "rating": 3,
        "date": "2026-11-26",
        "product": "LumaDesk Pro",
    },
    {
        "text": "Support agent Maya solved my warranty claim in under 10 minutes and sent a replacement immediately. Fantastic service!",
        "rating": 5,
        "date": "2026-11-28",
        "product": "Aura ANC Headphones",
    },
    {
        "text": "Great value for money! The Bluetooth speaker packs serious punch for such a compact size.",
        "rating": 4,
        "date": "2026-11-30",
        "product": "SonicCube Mini",
    },
    {
        "text": "Not worth the hype. Battery drains in four hours instead of the advertised twelve. Definitely returning this.",
        "rating": 1,
        "date": "2026-12-01",
        "product": "PulseWatch S3",
    },
    {
        "text": "Eco-friendly packaging was neat and secure, and the ceramic mugs arrived in spotless condition. Highly recommend!",
        "rating": 5,
        "date": "2026-12-02",
        "product": "Artisan Mug Set",
    },
    {
        "text": "Late delivery ruined a birthday gift. Courier left it at the wrong apartment building without calling.",
        "rating": 1,
        "date": "2026-12-03",
        "product": "KeyForge TKL",
    },
    {
        "text": "Good sound quality overall, though the ear cushions feel slightly tight after two hours of wear.",
        "rating": 4,
        "date": "2026-12-04",
        "product": "Aura ANC Headphones",
    },
    {
        "text": "Average experience. The app works fine for basic controls, but notifications are a bit inconsistent.",
        "rating": 3,
        "date": "2026-12-05",
        "product": "PureAir Mini",
    },
    {
        "text": "Ordered two lamps and only one was inside the sealed package. Still waiting on support to confirm the missing item.",
        "rating": 2,
        "date": "2026-12-06",
        "product": "LumaDesk Pro",
    },
    {
        "text": "Lightning-fast shipping and thoughtful thank-you card inside. Will definitely buy from this brand again!",
        "rating": 5,
        "date": "2026-12-07",
        "product": "HydroPeak 1L",
    },
    {
        "text": "The promo discount failed at checkout and payment got stuck on loading twice. Frustrating UX bug.",
        "rating": 2,
        "date": "2026-12-08",
        "product": "PulseLens Store App",
    },
    {
        "text": "Works well so far. Price is fair compared to competitors and setup only took five minutes.",
        "rating": 4,
        "date": "2026-12-09",
        "product": "BrewCraft Drip",
    },
    {
        "text": "Screen scratched right out of the box and the box had no foam insert. Unacceptable quality check.",
        "rating": 1,
        "date": "2026-12-10",
        "product": "PulseWatch S3",
    },
    {
        "text": "Refund was processed within 24 hours after my return was scanned. Smooth, hassle-free policy.",
        "rating": 5,
        "date": "2026-12-11",
        "product": "AeroFit Sneakers",
    },
    {
        "text": "It is fine for casual use, neither amazing nor bad. Delivers exactly what the listing states.",
        "rating": 3,
        "date": "2026-12-12",
        "product": "SonicCube Mini",
    },
    {
        "text": "Exceeded every expectation! Quiet motor, stainless steel finish, and blends frozen fruit effortlessly.",
        "rating": 5,
        "date": "2026-12-13",
        "product": "BlendPro 900",
    },
    {
        "text": "Package arrived late and the outer sleeve was torn. Customer service offered a quick 15% credit which helped.",
        "rating": 3,
        "date": "2026-12-14",
        "product": "Nomad Carry-On",
    },
    {
        "text": "Unresponsive live chat and unhelpful canned emails. I just wanted a simple invoice copy.",
        "rating": 2,
        "date": "2026-12-15",
        "product": "VoltFast 65W Charger",
    },
    {
        "text": "Comfortable sneakers with great cushioning for daily walks. True to size and vibrant color.",
        "rating": 5,
        "date": "2026-12-16",
        "product": "AeroFit Sneakers",
    },
    {
        "text": "Fair quality, slightly overpriced without a sale, but fast delivery made up for it.",
        "rating": 4,
        "date": "2026-12-17",
        "product": "Artisan Mug Set",
    },
]
