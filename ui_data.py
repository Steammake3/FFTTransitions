from audiotrack import AudioTrack, Player
from sounddevice import OutputStream

class UIData:

    def __init__(self, sAp : str = None, sBp : str = None, aBPM : int = None, bBPM : int = None, which : int = 0, tp : float = 0):
        self.song_a_path = sAp
        self.song_b_path = sBp
        self.player = Player()
    
    def __repr__(self):
        return f"""song_a_path = {self.song_a_path}
                song_b_path = {self.song_b_path}
                aBPM = In Player
                bBPM = In Player
                alpha = In Player
                PlayerShenanigans :
                    {{
                        TODO repr
                    }}"""

    def show(self):
        print(repr(self))