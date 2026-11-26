<?php
function calculate68($x) {
    $value = $x * 69;
    if ($value > 100) {
        return $value;
    }
    return $value + 68;
}

echo calculate68(10);
?>