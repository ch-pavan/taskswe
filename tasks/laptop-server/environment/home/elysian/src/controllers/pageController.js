const fs = require('fs');
const readFile = require('../utils/readFile');

const escape = (text) => String(text).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');

//One bookmark with the time it was added
const showBookmark = (bookmark) => {
    const added = new Date(bookmark.dateAdded).toLocaleString();
    return `<li><a href="${escape(bookmark.url)}">${escape(bookmark.title)}</a> <time>${added}</time></li>`;
}

//Puts the bookmarks of every folder in one list: the bar first, then folder by folder
function collectFolders(name, nodes, folders = []) {
    folders.push({ name, bookmarks: nodes.filter(node => node.url !== undefined) });
    for (const node of nodes) {
        if (node.url === undefined) {
            const inside = name === 'Bookmarks bar' ? node.title : `${name} / ${node.title}`;
            collectFolders(inside, node.children || [], folders);
        }
    }
    return folders;
}

const handlePage = (req, res) => {
    try {
        const template = fs.readFileSync('src/views/page.html', 'utf-8');
        const folders = collectFolders('Bookmarks bar', JSON.parse(readFile.readBookmarksFile()));
        const all = folders.flatMap(folder => folder.bookmarks);
        const newest = all.toSorted((a, b) => b.dateAdded - a.dateAdded).slice(0, 5);
        const parts = {
            count: all.length,
            newest: newest.map(showBookmark).join('\n'),
            folders: folders.map(folder => `<h2>${escape(folder.name)}</h2>\n<ul>${folder.bookmarks.map(showBookmark).join('\n')}</ul>`).join('\n')
        };
        res.send(template.replace(/{{(\w+)}}/g, (_, name) => parts[name]));
    }
    catch (err) {
        console.error(handlePage.name + ': ' + err)
        res.status(500).send('Error showing the page');
    }
};

module.exports = {
    handlePage
};
