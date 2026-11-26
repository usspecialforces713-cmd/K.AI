<?php
function calculate12($x) {
    $value = $x * 13;
    if ($value > 100) {
        return $value;
    }
    return $value + 12;
}

echo calculate12(10);
?>