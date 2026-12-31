const path = require('path')
const fs = require('fs');
const os = require('os');

const createBookmarksFile = (bookmarks) => {
    try {
        const filePath = path.join(__dirname, '../data/bookmarks.json');
        //Written somewhere else first, so there is never half a file if the power goes out
        const newPath = path.join(os.tmpdir(), `elysian-${process.pid}.json`);
        fs.writeFileSync(newPath, bookmarks, 'utf-8');
        fs.renameSync(newPath, filePath);
        //console.log(createBookmarksFile.name + ': Bookmarks are saved to ' + filePath);
    }
    catch (err) {
        console.error(createBookmarksFile.name + ': ' + err)
    }
}

module.exports = {
    createBookmarksFile
};