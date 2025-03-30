function hexToRgb(hex) {
    var result = /^#?([a-f\d]{2})([a-f\d]{2})([a-f\d]{2})$/i.exec(hex);
    return result ? {
        r: parseInt(result[1], 16) / 255,
        g: parseInt(result[2], 16) / 255,
        b: parseInt(result[3], 16) / 255
    } : null;
}

function isoCountryCodeToFlagEmoji(country) {
    if (country == 'None') {
        return ''
    }
    return String.fromCodePoint(...[...country.toUpperCase()].map(c => c.charCodeAt() + 0x1F1A5));
}

function setColor(hex) {
    var r = document.querySelector(':root');
    r.style.setProperty('--accent-color', hex);
}