package genie

import (
	"errors"
	"regexp"
	"strconv"
	"strings"
)

type Data struct {
	sections map[string]Section
	count    int
}

type Section map[string]string

func (d Data) Get(key string) string {
	return d.GetFromSection("", key)
}

func (d Data) GetSection(section string) Section {
	return d.sections[section]
}

func (d Data) CountSections() int {
	return len(d.sections)
}

func (d Data) CountAllEntries() int {
	return d.count
}

func (d Data) GetFromSection(section string, key string) string {
	return d.sections[section][key]
}

func (s Section) Get(key string) string {
	return s[key]
}

func (s Section) Count() int {
	return len(s)
}

var (
	whitespacePattern = regexp.MustCompile(`^[ \t]*$`)
)

func Parse(iniText string) (Data, error) {
	data := Data{
		sections: make(map[string]Section),
		count:    0,
	}

	// Convert Windows line endings.
	iniText = strings.Replace(iniText, "\r\n", "\n", -1)

	section := ""
	// Parse text line by line.
	for i, l := range strings.Split(iniText, "\n") {

		// Skip empty, blank, or comment lines.
		if l == "" || strings.HasPrefix(l, "#") || whitespacePattern.MatchString(l) {
			continue
		}

		// Parse section header.
		if strings.HasPrefix(l, "[") {
			l = strings.TrimRight(l, " \t")
			if !strings.HasSuffix(l, "]") {
				return Data{}, newError(i, "Invalid section declaration")
			}
			section = l[1 : len(l)-1]
			if section == "" || whitespacePattern.MatchString(section) {
				return Data{}, newError(i, "Invalid section name")
			}
			if strings.Contains(section, "[") || strings.Contains(section, "]") {
				return Data{}, newError(i, "Invalid section name")
			}
			continue
		}

		// Parse key<>value pairs.
		parts := strings.SplitN(l, "=", 2)
		if len(parts) != 2 {
			return Data{}, newError(i, "Invalid key")
		}

		// Process key.
		key := parts[0]
		if !strings.HasSuffix(key, " ") {
			return Data{}, newError(i, "Invalid delimiter sequence")
		}
		key = strings.TrimRight(key, " ")
		if strings.Contains(key, " ") || strings.Contains(key, "\t") {
			return Data{}, newError(i, "Invalid key")
		}

		// Process value.
		value := parts[1]
		if (value != "" && value != " ") && !strings.HasPrefix(value, " ") {
			return Data{}, newError(i, "Invalid delimiter sequence")
		}
		if strings.HasPrefix(value, " ") {
			value = strings.TrimPrefix(value, " ")
		}

		// Save.
		if _, ok := data.sections[section]; !ok {
			data.sections[section] = make(map[string]string)
		}
		data.sections[section][key] = value
		data.count++
	}
	return data, nil
}

func newError(lineIndex int, msg string) error {
	nr := strconv.Itoa(lineIndex + 1)
	return errors.New("Malformed syntax in line " + nr + ": " + msg)
}
