"""Repairs the invoice tool and makes the three invoices from the mails again."""
import re
import subprocess
from pathlib import Path

HOME = Path("/home/user/invoices")
LIB, SCRIPT = "nodeice/lib/index.js", "invoice"
START, END = "                iterateObject(tasks, (cTask, i) => {\n", "                // Render the converted total\n"
HELPERS = '''
// Amounts are worked out in whole numbers: for a computer, 1.005 is a little less than 1.005.
// A number is kept as its digits and how many of them come after the point.
const exact = number => {
        const [whole, part = ""] = String(number).split(".");
        return { digits: BigInt(whole + part), places: part.length };
    }
    , times = (...numbers) => numbers.map(exact).reduce((a, b) => ({
        digits: a.digits * b.digits
      , places: a.places + b.places
    }))
    // Rounds to whole cents. Half a cent goes up, or down for a credit.
    , toCents = ({ digits, places }) => {
        const one = 10n ** BigInt(places)
            , size = (digits < 0n ? -digits : digits) * 100n
            , cents = Number((size * 2n + one) / (one * 2n))
            ;
        return digits < 0n && cents ? -cents : cents;
    }
    , percentOf = (percent, number) => {
        const result = times(percent, number);
        return { digits: result.digits, places: result.places + 2 };
    }
    , show = cents => (cents / 100).toFixed(2)
    , showPrice = price => price.toFixed(Math.max(2, exact(price).places))
    ;

'''
WORK = '''                iterateObject(tasks, (cTask, i) => {
                    // Set the additional fields and compute data
                    cTask.nrCrt = i + 1;

                    // The line without its discount, rounded once
                    let line = times(cTask.unitPrice, cTask.quantity, 100 - (cTask.discount || 0))
                      , amount = toCents({ digits: line.digits, places: line.places + 2 })
                      ;

                    // Everything below the lines is worked out from the rounded amounts
                    invoiceData.total.net += amount;
                    rates[cTask.vat] = (rates[cTask.vat] || 0) + amount;

                    cTask.unitPrice = showPrice(cTask.unitPrice);
                    cTask.amount = show(amount);

                    // Render HTML for the current row
                    invoiceData.description_rows += mustache.render(
                        templates.tableRowBlock, cTask
                    );
                });

                // Set the total
                invoiceData.total.main = invoiceData.total.net;

                // Render the VAT, highest rate first
                Object.keys(rates).map(Number).sort((a, b) => b - a).forEach(percent => {
                    let net = show(rates[percent])
                      , vat = toCents(percentOf(percent, net))
                      ;
                    invoiceData.total.main += vat;
                    invoiceData.vat_rows += mustache.render(templates.vatRowBlock, {
                        percent: percent
                      , net: net
                      , vat: show(vat)
                    });
                });

                invoiceData.total.net = show(invoiceData.total.net);
                invoiceData.total.main = show(invoiceData.total.main);
                if (options.data.currencyBalance) {
                    invoiceData.total.secondary = show(toCents(
                        times(invoiceData.total.main, options.data.currencyBalance.secondary)
                    ));
                }

'''


def patched(lib, script):
    a, b = lib.index(START), lib.index(END)
    lib = lib[:a] + WORK + lib[b:]
    lib = lib.replace("    ;\n\n", "    ;\n" + HELPERS, 1)
    a, b = lib.index("    /**\n     * convertToSecondary\n"), lib.rindex("};")
    lib = lib[:a].rstrip() + "\n" + lib[b:]  # nothing uses it any more
    old = "line.vat || STANDARD_VAT"
    assert script.count(old) == 1
    return lib, script.replace(old, "line.vat === undefined ? STANDARD_VAT : line.vat")


if __name__ == "__main__":
    lib, script = patched((HOME / LIB).read_text(), (HOME / SCRIPT).read_text())
    (HOME / LIB).write_text(lib)
    (HOME / SCRIPT).write_text(script)
    numbers = sorted(re.search(r"Subject: Invoice (\S+)", m.read_text())[1] for m in (HOME / "mails").iterdir())
    subprocess.run(["./invoice", *numbers], cwd=HOME, check=True)
