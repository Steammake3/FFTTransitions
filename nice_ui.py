from PySide6.QtWidgets import QApplication, QWidget, QHBoxLayout, QVBoxLayout, \
    QFileDialog, QLabel, QLineEdit, QPushButton, QSlider
from PySide6.QtCore import Qt, QTimer
from pathlib import Path
from threading import Thread
from audiotrack import error_occured

from ui_data import UIData

def elide(strin : str, leng : int):
    if len(strin) <= leng: return strin
    ret = strin[0:leng-3] + "..."
    assert len(ret)==leng
    return ret

def select_song(label : QLabel):
    path, _ = QFileDialog.getOpenFileName(None, "Choose a song!", "", "MP3 Files (*.mp3)")

    if path:
        label.setText(elide(Path(path).name, 20))
        return path

    return None

def ssA():
    song_select = select_song(song_a_name_label)
    if song_select is None: return
    total_data.song_a_path = song_select

    song_a_name_label.setText("Loading...")
    Thread(target=total_data.player.audioA.load, args=(total_data.song_a_path, ), daemon=True).start()
    total_data.player.audioA.mark_as_unloaded()
def ssB():
    song_select = select_song(song_b_name_label)
    if song_select is None: return
    total_data.song_b_path = song_select

    song_b_name_label.setText("Loading...")
    Thread(target=total_data.player.audioB.load, args=(total_data.song_b_path, ), daemon=True).start()
    total_data.player.audioB.mark_as_unloaded()

def aBPM():
    try: total_data.player.audioA.bpm = float(song_a_bpm_input.text())
    except ValueError: total_data.player.audioA.bpm = None
def bBPM():
    try: total_data.player.audioB.bpm = float(song_b_bpm_input.text())
    except ValueError: total_data.player.audioB.bpm = None

def alphaset():
    total_data.player.set_alpha(which_slider.value()/1000000)
    total_data.player.set_progress()
def progset():
    if total_data.player.audioA.loaded and total_data.player.audioB.loaded:
        total_data.player.seek(progress_slider.value()/1000000)
    else:
        update_most()

def update_most():
    progress_slider.blockSignals(True)
    progress_slider.setValue(int(total_data.player.progress*1_000_000))
    progress_slider.blockSignals(False)

    if total_data.player.audioA.loaded_all_but_bpm: song_a_name_label.setText(elide(Path(total_data.song_a_path).name, 20))
    if total_data.player.audioB.loaded_all_but_bpm: song_b_name_label.setText(elide(Path(total_data.song_b_path).name, 20))

def ensure_inits_and_go():
    aBPM(); bBPM()
    try:
        total_data.player.audioA.length_in_beats = total_data.player.audioA.duration * total_data.player.audioA.bpm / 60
        total_data.player.audioB.length_in_beats = total_data.player.audioB.duration * total_data.player.audioB.bpm / 60
        total_data.player.audioA.loaded = True
        total_data.player.audioB.loaded = True
        alphaset()
    except (ValueError, AttributeError):
        #TODO: make error noise
        error_occured()
        return
    total_data.player.play_pause()
    print(f"Alpha: {total_data.player.alpha}, Mix Beats: {total_data.player.mix_beats}")

total_data = UIData()

app = QApplication([])

window = QWidget(windowTitle="FFT DJ")
window.setObjectName("window")
window.show()

most_update_loop = QTimer()
most_update_loop.timeout.connect(update_most)
most_update_loop.setInterval(30)
most_update_loop.start()

TITLEFONT = """font-family : "Courier New";
    font-size : 50px;
    font-weight : bold;
    color : #143b9c;"""

DEFONT = """font-family : "Courier New";
    font-size : 20px;
    color : #EEEEEE;
    """

ROUNDOUTLINE = """border-style : solid;
    border-width : 3px;
    border-color : #1ac7c4;
    border-radius : 10px;
"""

#19452e=Dark #427058=Light #102e1e=Even Darker!
app.setStyleSheet(f"""
    QWidget#window {{background-color : #102e1e;}}

    QPushButton {{
        {DEFONT}
        {ROUNDOUTLINE}
        background-color : #2c9be6;
    }}

    QPushButton::hover {{
        {DEFONT}
        {ROUNDOUTLINE}
        background-color : #2c88c7;
    }}

    QPushButton::pressed {{
        {DEFONT}
        {ROUNDOUTLINE}
        background-color : #2364b8;
    }}

    QLineEdit {{
        {DEFONT}
        {ROUNDOUTLINE}
        background-color : #2c9be6;
        max-width : 250px;
    }}

    QLabel {{
        {DEFONT}
    }}
""")

dmz = QVBoxLayout(window)

title = QLabel("FFT DJ")
title.setAlignment(Qt.AlignCenter)
title.setStyleSheet(TITLEFONT)

song_split = QHBoxLayout()

#Song
left_song, right_song = QVBoxLayout(), QVBoxLayout()
song_a_title, song_b_title = QLabel(text = "Song A"), QLabel(text = "Song B")
song_a_title.setAlignment(Qt.AlignmentFlag.AlignCenter); song_b_title.setAlignment(Qt.AlignmentFlag.AlignCenter)

song_a_menu, song_b_menu = QPushButton("Choose Song A!", flat=False), QPushButton("Choose Song B!", flat=False)

song_a_name_label, song_b_name_label = QLabel(text = "Choose"), QLabel(text = "Choose")
song_a_name_label.setAlignment(Qt.AlignmentFlag.AlignCenter); song_b_name_label.setAlignment(Qt.AlignmentFlag.AlignCenter)


song_a_menu.clicked.connect(ssA); song_b_menu.clicked.connect(ssB)

#BPM
song_a_bpm_input, song_b_bpm_input = QLineEdit(placeholderText="Enter BPM of song A"), QLineEdit(placeholderText="Enter BPM of song B")
song_a_bpm_input.setAlignment(Qt.AlignmentFlag.AlignCenter); song_b_bpm_input.setAlignment(Qt.AlignmentFlag.AlignCenter)
song_a_bpm_input.textChanged.connect(aBPM); song_b_bpm_input.textChanged.connect(bBPM)

#L
left_song.addWidget(song_a_title); left_song.addWidget(song_a_name_label)
left_song.addWidget(song_a_menu); left_song.addWidget(song_a_bpm_input)

#R
right_song.addWidget(song_b_title); right_song.addWidget(song_b_name_label)
right_song.addWidget(song_b_menu); right_song.addWidget(song_b_bpm_input)

#Settings
settings = QHBoxLayout()
play_pause_button = QPushButton("⏯️")
play_pause_button.setStyleSheet("font-size : 60px;")
play_pause_button.clicked.connect(ensure_inits_and_go)

slider_box = QVBoxLayout()
slider_box.setAlignment(Qt.AlignmentFlag.AlignCenter)

#Alpha
e_33label = QLabel("Transition from song A to song B")
e_33label.setAlignment(Qt.AlignmentFlag.AlignCenter)

alpha_val = QHBoxLayout()

miniLABEL = "font-size : 15px;"
e_33SongA = QLabel("Song A"); e_33SongA.setStyleSheet(miniLABEL)

which_slider = QSlider(Qt.Orientation.Horizontal, tickInterval=1)
which_slider.setMinimum(0); which_slider.setMaximum(1000000); which_slider.setValue(0)
which_slider.valueChanged.connect(alphaset)

e_33SongB = QLabel("Song B"); e_33SongB.setStyleSheet(miniLABEL)
alpha_val.addWidget(e_33SongA); alpha_val.addWidget(which_slider); alpha_val.addWidget(e_33SongB)

#Progress
e_34label = QLabel("Progress throughout the song")
e_34label.setAlignment(Qt.AlignmentFlag.AlignCenter)

progress_val = QHBoxLayout()

e_33_0pc = QLabel("0%"); e_33_0pc.setStyleSheet(miniLABEL)

progress_slider = QSlider(Qt.Orientation.Horizontal, tickInterval=1)
progress_slider.setMinimum(0); progress_slider.setMaximum(1000000); progress_slider.setValue(0)
progress_slider.valueChanged.connect(progset)

e_33_100pc = QLabel("100%"); e_33_100pc.setStyleSheet(miniLABEL)
progress_val.addWidget(e_33_0pc); progress_val.addWidget(progress_slider); progress_val.addWidget(e_33_100pc)

#All together now
slider_box.addWidget(e_33label)
slider_box.addLayout(alpha_val)
slider_box.addWidget(e_34label)
slider_box.addLayout(progress_val)

settings.addWidget(play_pause_button, 0)
settings.addLayout(slider_box, 1)

dmz.addLayout(song_split, 3)
dmz.addStretch(1)
dmz.addWidget(title, 0)
dmz.addStretch(1)
dmz.addLayout(settings, 1)

song_split.addStretch(1)
song_split.addLayout(left_song, 2); song_split.addStretch(1); song_split.addLayout(right_song, 2)
song_split.addStretch(1)

app.exec()