"""What an organizer offers on the day of a race."""

from pydantic import BaseModel


class Logistics(BaseModel):
    """What the organizer offers on the day."""

    bib_pickup_info: str = ""
    mandatory_gear_summary: str = ""
    refund_transfer_policy: str = ""
    has_bag_drop: bool = False
    has_showers: bool = False
    has_shuttle: bool = False
    includes_post_race_meal: bool = False
    includes_tshirt: bool = False
    includes_medal: bool = False
