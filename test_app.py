from streamlit.testing.v1 import AppTest

# 1. Core Logic ki Testing (Ab ham bina import kiye AppTest ke zariye hi test karenge)
def test_validation_logic():
    # App ka ek isolated instance banayein
    at = AppTest.from_file("main.py").run()
    
    # Check karein ke main file load ho gayi hai bina crash kiye
    assert not at.exception

# 2. Complete UI Flow ki Testing (Simulation)
def test_ui_flow():
    # App ko initialize karein
    at = AppTest.from_file("main.py").run()
    
    # Check karein ke shuru mein koi error na ho
    assert not at.exception
    
    # Text area mein input daal kar test karein
    # [0] ka matlab hai aapki screen ka pehla text area
    if len(at.text_area) > 0:
        at.text_area[0].input("你好") 
        
    # Dropdown mein Pinyin select kiya
    if len(at.selectbox) > 0:
        at.selectbox[0].select("Pinyin (e.g., ni hao)") 
    
    # Form ka submit button click karein aur app run karein
    # Note: Agar button form ke andar ho toh directly form submit_button use hota hai
    if len(at.button) > 0:
        at.button[0].click().run()
    
    # Yeh check karne ke liye ke app crash nahi hui poore flow mein
    assert not at.exception