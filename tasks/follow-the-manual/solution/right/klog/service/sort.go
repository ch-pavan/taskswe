package service

import (
	gosort "sort"

	"github.com/jotaen/klog/klog"
)

// Sort orders the records by date.
func Sort(rs []klog.Record, startWithOldest bool) []klog.Record {
	sorted := append([]klog.Record(nil), rs...)
	gosort.SliceStable(sorted, func(i, j int) bool {
		if startWithOldest {
			return !sorted[i].Date().IsAfterOrEqual(sorted[j].Date())
		}
		return !sorted[j].Date().IsAfterOrEqual(sorted[i].Date())
	})
	return sorted
}
