"use strict";

const fs = require("fs")
    , mustache = require("mustache")
    , iterateObject = require("iterate-object")
    ;

/**
 * Invoice
 * This is the constructor that creates a new instance containing the needed
 * methods.
 *
 * My copy of nodeice (https://github.com/IonicaBizau/nodeice). I took out the
 * PDF part, because I print from the browser, and added discounts and VAT.
 *
 * @name Invoice
 * @function
 * @param {Object} options The options for creating the new invoice:
 *
 *  - `config` (Object):
 *    - `template` (String): The HTML root template.
 *    - `tableRowBlock` (String): The HTML template of one line.
 *    - `vatRowBlock` (String): The HTML template of one VAT rate.
 *    - `secondaryBlock` (String): The HTML template of the converted total.
 *  - `data` (Object):
 *    - `currencyBalance` (Object): Only if the customer pays in another currency.
 *      - `main` (Number): The main balance.
 *      - `secondary` (Number): The converted main balance.
 *    - `tasks` (Array): An array with the tasks (description of the services you did).
 *    - `invoice` (Object): Information about invoice.
 *  - `seller` (Object): Information about seller.
 *  - `buyer` (Object): Information about buyer.
 */
module.exports = class NodeIce {

    constructor (options) {
        this.options = options;
        this.templates = null;
    }

    /**
     * initTemplates
     * Inits the HTML templates.
     *
     * @name initTemplates
     * @function
     * @param {Function} callback The callback function.
     */
    initTemplates (callback) {
        if (this.templates) {
            return callback(null, this.templates);
        }

        let config = this.options.config
          , read = file => fs.readFileSync(file, "utf8")
          ;

        try {
            this.templates = {
                root: read(config.template)
              , tableRowBlock: read(config.tableRowBlock)
              , vatRowBlock: read(config.vatRowBlock)
              , secondaryBlock: read(config.secondaryBlock)
            };
        } catch (e) {
            return callback(e);
        }
        callback(null, this.templates);
    }

    /**
     * toHtml
     * Renders the invoice in HTML format.
     *
     * @name toHtml
     * @function
     * @param {String} output An optional path to the output file.
     * @param {Function} callback The callback function.
     * @return {Invoice} The `Nodeice` instance.
     */
    toHtml (output, callback) {

        if (typeof output === "function") {
            callback = output;
            output = null;
        }

        let options = this.options
          , tasks = options.data.tasks
          , invoiceHtml = ""
          , rates = {}
          , invoiceData = {
                seller: options.seller
              , buyer: options.buyer
              , invoice: options.data.invoice
              , description_rows: ""
              , vat_rows: ""
              , secondary_row: ""
              , total: {
                    net: 0
                  , main: 0
                  , secondary: 0
                }
            }
          ;

        this.initTemplates((err, templates) => {
            if (err) { return callback(err); }

            try {
                iterateObject(tasks, (cTask, i) => {
                    // Set the additional fields and compute data
                    cTask.nrCrt = i + 1;

                    // Set the unit price of this row
                    cTask.unitPrice = cTask.unitPrice.toFixed(2);

                    // Build the amount, without the discount
                    let amount = cTask.unitPrice * cTask.quantity;
                    if (cTask.discount) {
                        amount -= amount * cTask.discount / 100;
                    }

                    // Sum the amount to the total
                    invoiceData.total.net += amount;

                    // Sum the amount and its VAT to the rate
                    let vat = Number((amount * cTask.vat / 100).toFixed(2))
                      , rate = rates[cTask.vat] || (rates[cTask.vat] = { net: 0, vat: 0 })
                      ;
                    rate.net += amount;
                    rate.vat += vat;

                    // Sum the converted amount to the converted total
                    if (options.data.currencyBalance) {
                        invoiceData.total.secondary += Number(
                            this.convertToSecondary(amount + vat).toFixed(2)
                        );
                    }

                    // Set the amount of this row
                    cTask.amount = amount.toFixed(2);

                    // Render HTML for the current row
                    invoiceData.description_rows += mustache.render(
                        templates.tableRowBlock, cTask
                    );
                });

                // Set the total
                invoiceData.total.main = invoiceData.total.net;

                // Render the VAT, highest rate first
                Object.keys(rates).map(Number).sort((a, b) => b - a).forEach(percent => {
                    let rate = rates[percent];
                    invoiceData.total.main += rate.vat;
                    invoiceData.vat_rows += mustache.render(templates.vatRowBlock, {
                        percent: percent
                      , net: rate.net.toFixed(2)
                      , vat: rate.vat.toFixed(2)
                    });
                });

                invoiceData.total.net = invoiceData.total.net.toFixed(2);
                invoiceData.total.main = invoiceData.total.main.toFixed(2);
                invoiceData.total.secondary = invoiceData.total.secondary.toFixed(2);

                // Render the converted total
                if (options.data.currencyBalance) {
                    invoiceData.balance = options.data.currencyBalance;
                    invoiceData.secondary_row = mustache.render(
                        templates.secondaryBlock, invoiceData
                    );
                }

                // Render the invoice HTML fields
                invoiceHtml = mustache.render(templates.root, invoiceData);
            } catch (e) {
                return callback(e);
            }

            // Output file
            if (typeof output === "string") {
                fs.writeFile(output, invoiceHtml, err => {
                    callback(err, invoiceHtml);
                });
                return;
            }

            // Callback the data
            callback(null, invoiceHtml);
        });

        return this;
    }

    /**
     * convertToSecondary
     * Converts a currency into another currency according to the currency
     * balance provided in the options
     *
     * @name convertToSecondary
     * @function
     * @param {Number} input The number that should be converted
     * @return {Number} The converted input
     */
    convertToSecondary (input) {
        return input * this.options.data.currencyBalance.secondary / this.options.data.currencyBalance.main;
    }
};
