"""
The pictures of the trial bosses' rooms, from the game's 3D models (issue #562).

    places.py   where players stood, from the logs
    client.py   the surfaces about a room, from the installed game
    granny.py   what a model's file holds
    skins.py    the textures on the models and on the ground
    ground.py   which of them is the floor, and which models are left out
    picture.py  the two pictures
    rooms.py    the rooms

scripts/extract_boss_rooms.py runs them. numpy, OpenCV and Pillow do the
work (requirements-maps.txt), which the app does not ship.
"""
