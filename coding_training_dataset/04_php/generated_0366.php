<?php
function calculate66($x) {
    $value = $x * 67;
    if ($value > 100) {
        return $value;
    }
    return $value + 66;
}

echo calculate66(10);
?>