import re

def isIpV4(input_string):
    regex_pattern = "^([0-9]|[1-9][0-9]|1[0-9][0-9]|2[0-4][0-9]|25[0-5])\.([0-9]|[1-9][0-9]|1[0-9][0-9]|2[0-4][0-9]|25[0-5])\.([0-9]|[1-9][0-9]|1[0-9][0-9]|2[0-4][0-9]|25[0-5])\.([0-9]|[1-9][0-9]|1[0-9][0-9]|2[0-4][0-9]|25[0-5])$"
    return bool(re.match(regex_pattern, input_string))


def getMacFromStr(input_string):
    macCheck = re.compile(r'(?:[0-9a-fA-F]:?){12}')
    return re.findall(macCheck, input_string)
    
    
def isValidPassphrase(password):
    length = len(password)
    if ' ' in password:
        return False
    if length < 8 or length > 32:
        return False
    return True


def isValidSsid(ssid):
    length = len(ssid)
    if length > 2 and length < 32:
        return True
    return False

def isValidHexCode(colour):
    return bool(re.search(r'^#(?:[0-9a-fA-F]{3}){1,2}$', colour))
    
class DictObj():
    
    def __init__(self, dictionary=None):
        if dictionary:
            for key, val in dict(dictionary).items():
                setattr(self, key, val)
    
    def __getitem__(self, key):
        return getattr(self, key)
    
    
    def __setitem__(self, key, val):
        setattr(self, key, val)

        
    def __str__(self):
        return str(vars(self))
    
    
if __name__ == "__main__":
    assert(isIpV4("test") == False)
    assert(isIpV4("8.8.8.8") == True)
    assert(isIpV4("FE80::0202:B3FF:FE1E:8329") == False)
    
    assert(isValidPassphrase("test") == False)
    assert(isValidPassphrase("testtest") == True)
    assert(isValidPassphrase("tes t") == False)
    assert(isValidPassphrase("ttttttttttttttttttttttttttttttttt") == False)
    
    assert(isValidSsid("t") == False)
    assert(isValidSsid("test") == True)
    assert(isValidSsid("ttttttttttttttttttttttttttttttttt") == False)
    
    dictionary = {"A":"a", "B":"b"}
    d = DictObj(dictionary)
    assert(d.A == "a")
    assert(d["A"] == "a")
    d.A = "b"
    assert(d.A == "b")
    assert(d["A"] == "b")
    d.B = "a"
    assert(d.B == "a")
    assert(d["B"] == "a")
    assert(str(d) == "{'A': 'b', 'B': 'a'}")

    assert(isValidHexCode('#e30073') == True)
    assert(isValidHexCode('#e300735') == False)
    assert(isValidHexCode('e30073') == False)

